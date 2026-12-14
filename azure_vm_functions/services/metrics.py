from utils.common import stamp

GB = 1024 ** 3
METRICS = ["Percentage CPU", "Network In Total", "Network Out Total",
           "Disk Read Bytes", "Disk Write Bytes"]

def collect_metrics(monitor, vm_id, start, end):
    result = monitor.metrics.list(
        vm_id, timespan=f"{stamp(start)}/{stamp(end)}", interval="PT1H",
        metricnames=",".join(METRICS), aggregation="Average,Maximum,Total"
    )
    values = {}
    for metric in result.value:
        name = metric.name.value
        points = [point for series in (metric.timeseries or [])
                  for point in (series.data or [])]
        if name == "Percentage CPU":
            averages = [p.average for p in points if p.average is not None]
            maximums = [p.maximum for p in points if p.maximum is not None]
            values["cpu_avg"] = sum(averages) / len(averages) if averages else None
            values["cpu_max"] = max(maximums) if maximums else None
            values["cpu_points"] = len(averages)
        else:
            totals = [p.total for p in points if p.total is not None]
            values[name] = sum(totals) / GB if totals else None
    return values
