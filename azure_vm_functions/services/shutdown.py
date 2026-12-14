import logging
import os
from azure.identity import DefaultAzureCredential
from azure.mgmt.compute import ComputeManagementClient
from services.compute import power_state


def run_auto_shutdown():
    """Inspect tagged VMs and optionally deallocate running instances."""
    subscription_id = os.environ["AZURE_SUBSCRIPTION_ID"]
    target_rg = os.environ["TARGET_RESOURCE_GROUP"]
    dry_run = os.getenv("DRY_RUN", "true").lower() != "false"
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    compute_client = ComputeManagementClient(credential, subscription_id)
    tagged_vms, running_vms, deallocated_vms, failed_vms = [], [], [], []
    for vm in compute_client.virtual_machines.list(target_rg):
        vm_name = vm.name
        tags = {key.lower(): value for key, value in (vm.tags or {}).items()}
        if str(tags.get("auto_shutdown", "")).strip().lower() != "true":
            continue
        tagged_vms.append(vm_name)
        try:
            state = power_state(compute_client, target_rg, vm_name)
            logging.info("VM: %s | State: %s", vm_name, state)
            if state.lower() != "running":
                logging.info("Skipping VM %s because it is not running", vm_name)
                continue
            running_vms.append(vm_name)
            if dry_run:
                logging.warning("DRY RUN: Would deallocate VM %s", vm_name)
                continue
            logging.warning("Starting deallocation for VM %s", vm_name)
            operation = compute_client.virtual_machines.begin_deallocate(target_rg, vm_name)
            operation.result()
            deallocated_vms.append(vm_name)
            logging.info("Successfully deallocated VM %s", vm_name)
        except Exception:
            failed_vms.append(vm_name)
            logging.exception("Failed processing VM %s", vm_name)
    result = {
        "status": "Completed with errors" if failed_vms else "Completed",
        "dry_run": dry_run, "target_resource_group": target_rg,
        "tagged_vms": tagged_vms, "running_vms": running_vms,
        "deallocated_vms": deallocated_vms, "failed_vms": failed_vms
    }
    return result
