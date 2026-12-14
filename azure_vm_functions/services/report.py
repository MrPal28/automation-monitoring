import io
import logging
import os
import uuid
from calendar import monthrange
from datetime import datetime, timedelta

from azure.identity import DefaultAzureCredential
from azure.mgmt.compute import ComputeManagementClient
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.costmanagement import CostManagementClient
from azure.storage.blob import BlobServiceClient
from openpyxl import Workbook

from utils.common import UTC, stamp, num, classify
from services.compute import power_state
from services.metrics import collect_metrics
from services.costs import query_cost, resource_cost
from services.excel import row_sheet

def build_report():
    subscription = os.environ["AZURE_SUBSCRIPTION_ID"]
    storage_account = os.environ["REPORT_STORAGE_ACCOUNT"]
    container = os.getenv("REPORT_CONTAINER", "vm-reports")
    now = datetime.now(UTC)
    analysis_start = now - timedelta(days=7)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    days_in_month = monthrange(now.year, now.month)[1]
    elapsed_days = max((now - month_start).total_seconds() / 86400, 1 / 24)
    report_id = str(uuid.uuid4())
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    compute = ComputeManagementClient(credential, subscription)
    monitor = MonitorManagementClient(credential, subscription)
    cost_client = CostManagementClient(credential)
    cost_error = None
    try:
        week_cost, currency, week_ok = query_cost(
            cost_client, subscription, analysis_start, now)
        month_cost, month_currency, month_ok = query_cost(
            cost_client, subscription, month_start, now)
        currency = month_currency or currency
    except Exception as error:
        logging.exception("Cost Management unavailable")
        week_cost, month_cost, currency = {}, {}, None
        week_ok = month_ok = False
        cost_error = str(error)

    virtual_machines = list(compute.virtual_machines.list_all())
    all_disks = list(compute.disks.list())
    disk_map = {disk.id.lower(): disk for disk in all_disks}
    unattached_disks = [disk for disk in all_disks
                        if not disk.managed_by and not disk.managed_by_extended]
    inventory, utilization, costs, audits, disk_analysis = [], [], [], [], []
    # Optional estimate: number of VM compute hours avoided per day.
    raw_hours = os.getenv("SHUTDOWN_HOURS_PER_DAY", "").strip()
    shutdown_hours = None
    if raw_hours:
        try:
            hours = float(raw_hours)
            if not 0 <= hours <= 24:
                raise ValueError("Must be between 0 and 24")
            shutdown_hours = hours
        except ValueError:
            logging.warning("Invalid SHUTDOWN_HOURS_PER_DAY; savings will be unavailable")

    for vm in virtual_machines:
        resource_group = vm.id.lower().split("/resourcegroups/")[1].split("/")[0]
        tags = {key.lower(): value for key, value in (vm.tags or {}).items()}
        auto_shutdown = str(tags.get("auto_shutdown", "")).strip().lower() == "true"
        try:
            state = power_state(compute, resource_group, vm.name)
        except Exception as error:
            logging.warning("Power state unavailable for %s: %s", vm.name, error)
            state = "Unknown"
        running = state.lower() == "running"
        shutdown_eligible = auto_shutdown and running
        os_disk = vm.storage_profile.os_disk
        attached_ids = []
        if os_disk and os_disk.managed_disk and os_disk.managed_disk.id:
            attached_ids.append(os_disk.managed_disk.id)
        for disk in (vm.storage_profile.data_disks or []):
            if disk.managed_disk and disk.managed_disk.id:
                attached_ids.append(disk.managed_disk.id)
        attached_disks = [disk_map[disk_id.lower()] for disk_id in attached_ids
                          if disk_id.lower() in disk_map]
        disk_size = sum(disk.disk_size_gb or 0 for disk in attached_disks)
        disk_types = ", ".join(sorted(set(str(disk.sku.name) for disk in attached_disks
                                           if disk.sku)))
        created = getattr(vm, "time_created", None)
        for disk in attached_disks:
            disk_analysis.append({
                "VM Name": vm.name, "Disk ID": disk.id, "Disk Name": disk.name,
                "Attachment Status": "Attached", "Disk Size (GB)": disk.disk_size_gb,
                "Disk Type": str(disk.sku.name) if disk.sku else None,
                "Actual Disk Cost (MTD)": num(resource_cost(month_cost, disk.id)) if month_ok else None,
                "Cost Currency": currency
            })
        inventory.append({
            "Subscription ID": subscription, "Resource Group": resource_group,
            "Instance ID": vm.id, "VM Name": vm.name, "Region": vm.location,
            "Instance Type": vm.hardware_profile.vm_size,
            "Environment Tag": tags.get("environment"), "Owner Tag": tags.get("owner"),
            "Launch Time": stamp(created), "Current State": state,
            "Auto-Shutdown Tag": auto_shutdown,
            "OS Disk Name": os_disk.name if os_disk else None,
            "Data Disk Count": len(vm.storage_profile.data_disks or []),
            "Disk Type": disk_types, "Provisioned Disk Size (GB)": disk_size
        })
        metric_error = None
        try:
            metrics = collect_metrics(monitor, vm.id, analysis_start, now)
        except Exception as error:
            logging.warning("Metrics unavailable for %s: %s", vm.name, error)
            metrics, metric_error = {}, str(error)
        cpu_avg, cpu_max = metrics.get("cpu_avg"), metrics.get("cpu_max")
        network_in, network_out = metrics.get("Network In Total"), metrics.get("Network Out Total")
        disk_read, disk_write = metrics.get("Disk Read Bytes"), metrics.get("Disk Write Bytes")
        network_total = (network_in + network_out if network_in is not None
                         and network_out is not None else None)
        disk_total = (disk_read + disk_write if disk_read is not None
                      and disk_write is not None else None)
        sufficient = (metrics.get("cpu_points", 0) >= 24 and cpu_avg is not None
                      and cpu_max is not None and network_total is not None
                      and disk_total is not None)
        if not sufficient:
            idle = "Insufficient Data"
        elif cpu_avg < 5 and cpu_max < 20 and network_total < 1 and disk_total < 1:
            idle = "Yes"
        else:
            idle = "No"
        recommendation = ("Review" if idle == "Yes" else "Keep Running"
                          if idle == "No" else "Insufficient Data")
        utilization.append({
            "Instance ID": vm.id, "VM Name": vm.name,
            "CPU Average (%)": num(cpu_avg), "CPU Maximum (%)": num(cpu_max),
            "Network In (GB)": num(network_in), "Network Out (GB)": num(network_out),
            "Disk Read (GB)": num(disk_read), "Disk Write (GB)": num(disk_write),
            "Analysis Start Time": stamp(analysis_start), "Analysis End Time": stamp(now),
            "Metrics Availability": "Sufficient" if sufficient else "Insufficient",
            "Potentially Idle": idle, "Average CPU Threshold (%)": 5,
            "Maximum CPU Threshold (%)": 20,
            "Network Activity": classify(network_total, 1),
            "Disk Activity": classify(disk_total, 1),
            "Idle Recommendation": recommendation, "Metric Error": metric_error
        })
        billed_cost = resource_cost(week_cost, vm.id) if week_ok else None
        monthly_compute = resource_cost(month_cost, vm.id, True) if month_ok else None
        monthly_total = resource_cost(month_cost, vm.id) if month_ok else None
        managed_disk_cost = (sum(resource_cost(month_cost, disk.id) for disk in attached_disks)
                             if month_ok else None)
        monthly_run_rate = (monthly_compute / elapsed_days * days_in_month
                            if monthly_compute is not None else None)
        # MTD spend is a historical estimate, not the Azure VM SKU price.
        # Extrapolate only when there is positive observed compute spend.
        hourly_estimate = (monthly_compute / (elapsed_days * 24)
                           if monthly_compute is not None and monthly_compute > 0 else None)
        # Savings apply only to running, tagged VMs; disk/network charges can remain.
        daily_savings = (hourly_estimate * shutdown_hours
                         if shutdown_eligible and hourly_estimate is not None
                         and shutdown_hours is not None else None)
        monthly_savings = (daily_savings * days_in_month
                           if daily_savings is not None else None)
        costs.append({
            "Record Type": "VM", "Instance ID": vm.id, "VM Name / Disk Name": vm.name,
            "Actual Billed Cost (7d)": num(billed_cost),
            "Monthly VM Compute Cost (MTD)": num(monthly_compute),
            "Actual Monthly Cost (MTD)": num(monthly_total),
            "Estimated Monthly Run Rate": num(monthly_run_rate),
            "Estimated Hourly Compute Cost": num(hourly_estimate),
            "Potential Daily Savings": num(daily_savings),
            "Potential Monthly Savings": num(monthly_savings), "Cost Currency": currency,
            "Billing Data Timestamp": stamp(now) if month_ok else None,
            "Cost Attribution Status": "Resource-level query" if month_ok else "Unavailable",
            "Managed Disk Cost (MTD)": num(managed_disk_cost),
            "Unattached Disk Count": None, "Unattached Disk Cost": None
        })
        audits.append({
            "Report ID": report_id, "Instance ID": vm.id, "VM Name": vm.name,
            "Shutdown Eligible": shutdown_eligible, "Pre-Shutdown State": state,
            "Report Generated At": stamp(now),
            "Shutdown Scheduled Time": "20:00 Asia/Kolkata",
            "Shutdown Result": "Pending" if shutdown_eligible else "Skipped (not eligible)",
            "Shutdown Completion Time": None, "Error Details": None
        })

    for disk in unattached_disks:
        disk_cost = resource_cost(month_cost, disk.id) if month_ok else None
        disk_analysis.append({
            "VM Name": None, "Disk ID": disk.id, "Disk Name": disk.name,
            "Attachment Status": "Unattached", "Disk Size (GB)": disk.disk_size_gb,
            "Disk Type": str(disk.sku.name) if disk.sku else None,
            "Actual Disk Cost (MTD)": num(disk_cost), "Cost Currency": currency
        })
        costs.append({
            "Record Type": "Unattached Disk", "Instance ID": disk.id,
            "VM Name / Disk Name": disk.name,
            "Actual Billed Cost (7d)": num(resource_cost(week_cost, disk.id)) if week_ok else None,
            "Monthly VM Compute Cost (MTD)": None,
            "Actual Monthly Cost (MTD)": num(disk_cost),
            "Estimated Monthly Run Rate": None,
            "Estimated Hourly Compute Cost": None,
            "Potential Daily Savings": None, "Potential Monthly Savings": None,
            "Cost Currency": currency,
            "Billing Data Timestamp": stamp(now) if month_ok else None,
            "Cost Attribution Status": "Resource-level query" if month_ok else "Unavailable",
            "Managed Disk Cost (MTD)": None, "Unattached Disk Count": 1,
            "Unattached Disk Cost": num(disk_cost)
        })

    running_count = sum(item["Current State"].lower() == "running" for item in inventory)
    stopped_count = sum(item["Current State"].lower() in ("stopped", "deallocated")
                        for item in inventory)
    summary = [
        ("Report ID", report_id), ("Subscription ID", subscription),
        ("Report Generated At", stamp(now)), ("Total Instances", len(virtual_machines)),
        ("Running Instances", running_count), ("Stopped Instances", stopped_count),
        ("Potentially Idle Instances", sum(item["Potentially Idle"] == "Yes" for item in utilization)),
        ("Auto-Shutdown Enabled", sum(item["Auto-Shutdown Tag"] for item in inventory)),
        ("Shutdown Eligible", sum(item["Shutdown Eligible"] for item in audits)),
        ("Actual Monthly Cost (MTD)", num(sum(month_cost.values())) if month_ok else None),
        ("Estimated Monthly Run Rate", num(sum(item["Estimated Monthly Run Rate"] or 0
                                             for item in costs)) if month_ok else None),
        ("Potential Monthly Savings",
         num(sum(item["Potential Monthly Savings"] or 0 for item in costs))
         if shutdown_hours is not None and month_ok and all(
             item["Potential Monthly Savings"] is not None
             for item in costs if item["Record Type"] == "VM" and any(
                 audit["Instance ID"] == item["Instance ID"] and audit["Shutdown Eligible"]
                 for audit in audits)) else None),
        ("Shutdown Hours Per Day Assumed", shutdown_hours),
        ("Total Managed Disk Cost (MTD)",
         num(sum(resource_cost(month_cost, disk.id) for disk in all_disks)) if month_ok else None),
        ("Unattached Disks", len(unattached_disks)), ("Cost Currency", currency),
        ("Cost Data Status", "Available" if month_ok else "Unavailable"),
        ("Cost Error", cost_error), ("Report Generation Status", "Success")
    ]
    workbook = Workbook()
    workbook.remove(workbook.active)
    row_sheet(workbook, "Executive Summary", [{"Metric": key, "Value": value} for key, value in summary])
    row_sheet(workbook, "VM Inventory", inventory)
    row_sheet(workbook, "VM Utilization", utilization)
    row_sheet(workbook, "Cost Analysis", costs)
    row_sheet(workbook, "Disk Analysis", disk_analysis)
    row_sheet(workbook, "Shutdown Audit", audits)
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    blob_service = BlobServiceClient(
        f"https://{storage_account}.blob.core.windows.net", credential=credential)
    filename = f"vm-report-{now:%Y%m%dT%H%M%SZ}-{report_id}.xlsx"
    blob_service.get_blob_client(container=container, blob=filename).upload_blob(
        output, overwrite=False)
    # The HTTP response contains the complete report, not only metadata.
    return {
        "report_id": report_id,
        "generated_at": stamp(now),
        "subscription_id": subscription,
        "blob_name": filename,
        "container": container,
        "vm_count": len(virtual_machines),
        "shutdown_eligible": sum(item["Shutdown Eligible"] for item in audits),
        "cost_status": "Available" if month_ok else "Unavailable",
        "executive_summary": {key: value for key, value in summary},
        "vm_inventory": inventory,
        "vm_utilization": utilization,
        "cost_analysis": costs,
        "disk_analysis": disk_analysis,
        "shutdown_audit": audits,
        "report_notes": {
            "savings_method": "MTD compute spend / elapsed hours * configured shutdown hours per day * days in current month",
            "savings_status": ("Estimated from historical cost; not guaranteed"
                               if shutdown_hours is not None and month_ok
                               else "Unavailable; set SHUTDOWN_HOURS_PER_DAY and ensure compute cost data exists"),
            "idle_thresholds": "CPU average <5%, CPU max <20%, network <1 GB and disk <1 GB over 7 days; >=24 CPU samples",
            "cost_attribution": "Resource ID based Cost Management ActualCost query; some shared or unallocated costs may be excluded",
            "shutdown_audit_status": "Pre-shutdown eligibility only; not confirmation of deallocation"
        }
    }
