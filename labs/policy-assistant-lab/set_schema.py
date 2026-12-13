"""Declare the grounded data store's metadata fields filterable (Lab step 2).

Agent Search filters only on fields marked indexable. Run this before the
first import; if you change it later, the store re-indexes.

    python set_schema.py projects/P/locations/eu/collections/C/dataStores/D
"""
import json
import sys

from google.api_core.client_options import ClientOptions
from google.cloud import discoveryengine_v1 as de

keyword = {"type": "string", "indexable": True, "retrievable": True, "dynamicFacetable": False}
SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "title": {"type": "string", "retrievable": True, "searchable": True,
                  "keyPropertyMapping": "title"},
        "country": keyword, "audience": keyword, "grade_band": keyword,
        "version": {"type": "number", "retrievable": True, "indexable": True},
        "effective_from": {"type": "string", "retrievable": True},
        "owner": {"type": "string", "retrievable": True},
    },
}

data_store = sys.argv[1]
location = data_store.split("/")[3]
endpoint = ("discoveryengine.googleapis.com" if location == "global"
            else f"{location}-discoveryengine.googleapis.com")
client = de.SchemaServiceClient(client_options=ClientOptions(api_endpoint=endpoint))
operation = client.update_schema(request=de.UpdateSchemaRequest(
    schema=de.Schema(name=f"{data_store}/schemas/default_schema", json_schema=json.dumps(SCHEMA)),
    allow_missing=True))
print("updating schema ...")
operation.result(timeout=1800)
print("country, audience and grade_band are now filterable")
