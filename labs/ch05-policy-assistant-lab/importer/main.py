"""Event-driven freshness: re-import the policy manifest whenever it is written.

Eventarc delivers a Cloud Storage "object finalized" event for the manifest
bucket to this small Cloud Run service, which starts an import in Agent
Search. It is adapted from the sample's start_connector_run.py. With FULL
reconciliation, a version that the manifest no longer lists is removed, so
the old text stops being retrievable when the new one arrives.

Environment: DATA_STORE (the grounded data store's full resource path).
"""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from google.api_core.client_options import ClientOptions
from google.cloud import discoveryengine_v1 as de

DATA_STORE = os.environ["DATA_STORE"]
LOCATION = DATA_STORE.split("/")[3]
ENDPOINT = ("discoveryengine.googleapis.com" if LOCATION == "global"
            else f"{LOCATION}-discoveryengine.googleapis.com")
client = de.DocumentServiceClient(client_options=ClientOptions(api_endpoint=ENDPOINT))


def start_import(bucket: str, name: str) -> str:
    operation = client.import_documents(request=de.ImportDocumentsRequest(
        parent=f"{DATA_STORE}/branches/default_branch",
        gcs_source=de.GcsSource(input_uris=[f"gs://{bucket}/{name}"], data_schema="document"),
        reconciliation_mode=de.ImportDocumentsRequest.ReconciliationMode.FULL))
    return operation.operation.name


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        bucket, name = body.get("bucket", ""), body.get("name", "")
        if name.endswith(".jsonl"):
            print(json.dumps({"message": "import started", "object": f"gs://{bucket}/{name}",
                              "operation": start_import(bucket, name)}), flush=True)
        self.send_response(204)
        self.end_headers()


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
