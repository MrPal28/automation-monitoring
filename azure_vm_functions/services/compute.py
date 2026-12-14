def power_state(compute, resource_group, vm_name):
    instance = compute.virtual_machines.instance_view(resource_group, vm_name)
    states = [status.code.split("/")[-1]
              for status in (instance.statuses or [])
              if status.code and status.code.startswith("PowerState/")]
    return states[-1] if states else "Unknown"
