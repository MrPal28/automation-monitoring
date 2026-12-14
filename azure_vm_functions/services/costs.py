from azure.mgmt.costmanagement.models import (
    QueryDefinition, QueryDataset, QueryAggregation, QueryGrouping, QueryTimePeriod
)

def query_cost(client, subscription, start, end):
    parameters = QueryDefinition(
        type="ActualCost", timeframe="Custom",
        time_period=QueryTimePeriod(from_property=start, to=end),
        dataset=QueryDataset(
            granularity="None",
            aggregation={"cost": QueryAggregation(name="Cost", function="Sum")},
            grouping=[QueryGrouping(type="Dimension", name="ResourceId"),
                      QueryGrouping(type="Dimension", name="ServiceName")]
        )
    )
    result = client.query.usage(f"/subscriptions/{subscription}", parameters)
    if not result or not result.rows:
        return {}, None, False
    columns = [column.name.lower() for column in result.columns]
    records = {}
    currency = None
    for row in result.rows:
        item = dict(zip(columns, row))
        resource_id = str(item.get("resourceid") or "").lower()
        if not resource_id:
            continue
        service = str(item.get("servicename") or "").lower()
        value = float(item.get("cost") or 0)
        key = (resource_id, service)
        records[key] = records.get(key, 0) + value
        currency = item.get("currency") or currency
    return records, currency, True


def resource_cost(records, resource_id, compute_only=False):
    resource_id = resource_id.lower()
    return sum(value for (resource, service), value in records.items()
               if resource == resource_id
               and (not compute_only or "virtual machine" in service))
