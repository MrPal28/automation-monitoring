# Modular Azure VM Function App

Python v2 Azure Functions application with the same two function names, POST routes, function-key authentication, report response schema, and dry-run default as the original.

## Modules
- `function_app.py`: HTTP triggers and response handling.
- `services/report.py`: VM inventory, utilization, cost, disk, audit, report orchestration, and blob upload.
- `services/shutdown.py`: tagged VM shutdown workflow.
- `services/compute.py`: power-state lookup.
- `services/metrics.py`: Azure Monitor metric retrieval.
- `services/costs.py`: Azure Cost Management queries and resource attribution.
- `services/excel.py`: workbook sheet formatting.
- `utils/common.py`: shared formatting and classification helpers.

## Required app settings
- `AZURE_SUBSCRIPTION_ID`: Azure subscription for both functions.
- `REPORT_STORAGE_ACCOUNT`: storage account for Excel report uploads.
- `REPORT_CONTAINER`: optional, defaults to `vm-reports`; create the container beforehand.
- `TARGET_RESOURCE_GROUP`: resource group for the shutdown function.
- `DRY_RUN`: defaults to `true`; **only** `false` permits actual VM deallocation.
- `SHUTDOWN_HOURS_PER_DAY`: optional 0-24 hours for savings estimation.
- `AzureWebJobsStorage`: standard Azure Functions host storage setting.
- `FUNCTIONS_WORKER_RUNTIME`: `python`.

## Run and deploy
1. Use a supported Azure Functions Python runtime and install dependencies: `pip install -r requirements.txt`.
2. Set the app settings in Azure or in a local `local.settings.json` (do not commit secrets).
3. From this project root, run `func start` to test locally.
4. Deploy from this project root using your existing deployment process (e.g. `func azure functionapp publish YOUR_APP_NAME`).
5. Verify both POST endpoints with a function key. Keep `DRY_RUN=true` until the shutdown scope is verified.

## Notes
- The report returns the full JSON data in the HTTP response and also uploads an Excel workbook.
- The audit sheet is pre-shutdown eligibility only; it does not confirm a VM was deallocated.
- Refactoring preserves existing cost and metric calculation assumptions; they should be separately validated against actual Azure billing/metric data.
- This refactor is structural, not a guarantee of faster execution. Large subscriptions may need batching, concurrency limits, pagination review, and an asynchronous report workflow.
- `host.json` and `requirements.txt` are copied unchanged.
