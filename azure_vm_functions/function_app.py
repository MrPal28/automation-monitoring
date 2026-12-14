"""Azure Functions HTTP entry points (Python v2 programming model)."""
import json
import logging
import azure.functions as func
from services.report import build_report
from services.shutdown import run_auto_shutdown

app = func.FunctionApp()


@app.function_name(name="generate_vm_report")
@app.route(route="generate-vm-report", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def generate_vm_report(req: func.HttpRequest) -> func.HttpResponse:
    try:
        logging.info("Starting Azure VM report generation")
        result = build_report()
        logging.info("VM report generated successfully")
        return func.HttpResponse(json.dumps(result), mimetype="application/json", status_code=200)
    except Exception as error:
        logging.exception("VM report generation failed")
        return func.HttpResponse(json.dumps({"status": "Failure", "error": str(error)}),
                                 mimetype="application/json", status_code=500)


@app.function_name(name="check_vm_auto_shutdown")
@app.route(route="check_vm_auto_shutdown", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def check_vm_auto_shutdown(req: func.HttpRequest) -> func.HttpResponse:
    logging.info("========== VM AUTO-SHUTDOWN STARTED ==========")
    try:
        result = run_auto_shutdown()
        logging.info("========== SUMMARY: %s ==========" , result)
        return func.HttpResponse(json.dumps(result), mimetype="application/json",
                                 status_code=207 if result["failed_vms"] else 200)
    except Exception as error:
        logging.exception("VM auto-shutdown failed")
        return func.HttpResponse(json.dumps({"status": "Failure", "error": str(error)}),
                                 mimetype="application/json", status_code=500)
