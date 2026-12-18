"""The search service behind search_policies.

Set POLICY_SEARCH=agent_search to query your Agent Search engines (Lab
steps 2 and 6 on Google Cloud). Leave it unset, or set it to local, to use
the local index in local_index.py, which needs no cloud account.

Both return a list of passages, each a dict with doc_id, section, version,
effective_from, title and text, best first.
"""
import os
import re
from functools import lru_cache
from pathlib import Path

from .local_index import FilterError, get_index, parse_policy  # noqa: F401  (re-exported)

BACKEND = os.environ.get("POLICY_SEARCH", "local")


def search(query: str, filter: str | None = None, top_k: int = 5,
           index: str = "grounded") -> list[dict]:
    """Search one of the two indexes. A filter that cannot be parsed raises FilterError."""
    if BACKEND == "agent_search":
        return _agent_search(query, filter, top_k, index)
    return get_index(index).search(query, filter=filter, top_k=top_k)


# --- Agent Search -----------------------------------------------------------
# The serving config of each engine that the sample's Terraform creates:
# projects/P/locations/L/collections/C/engines/E/servingConfigs/default_search
# Put them in app/.env as GROUNDED_SERVING_CONFIG and SAMPLE_SERVING_CONFIG.

@lru_cache(maxsize=1)
def _client(location: str):
    from google.api_core.client_options import ClientOptions
    from google.cloud import discoveryengine_v1 as de
    endpoint = ("discoveryengine.googleapis.com" if location == "global"
                else f"{location}-discoveryengine.googleapis.com")
    return de.SearchServiceClient(client_options=ClientOptions(api_endpoint=endpoint))


@lru_cache(maxsize=256)
def _doc_id_for_link(link: str) -> str:
    """The sample's data store gives files hashed IDs; read the ID from the file itself."""
    rel = link.split("/", 3)[3] if link.startswith("gs://") else link
    local = Path(__file__).resolve().parents[1] / "data" / "library" / rel
    if local.exists():
        return parse_policy(local.read_text())[0]
    return rel


def _sections(text: str):
    """Split an extractive segment back into numbered policy sections."""
    for m in re.finditer(r"(?m)^\s*(\d+(?:\.\d+)?) (.+)$", text):
        if m.group(1) != "1" or not m.group(2).startswith("Purpose"):
            yield m.group(1), m.group(2).strip()


def _agent_search(query, filter, top_k, index):
    from google.cloud import discoveryengine_v1 as de
    from google.protobuf.json_format import MessageToDict

    serving_config = os.environ[f"{index.upper()}_SERVING_CONFIG"]
    location = serving_config.split("/")[3]
    spec = de.SearchRequest.ContentSearchSpec(
        extractive_content_spec=de.SearchRequest.ContentSearchSpec.ExtractiveContentSpec(
            max_extractive_segment_count=1))
    request = de.SearchRequest(serving_config=serving_config, query=query,
                               filter=filter or "", page_size=top_k,
                               content_search_spec=spec)
    passages = []
    for result in _client(location).search(request).results:
        doc = MessageToDict(result.document._pb)
        meta = doc.get("structData", {})
        derived = doc.get("derivedStructData", {})
        doc_id = doc.get("id") if meta else _doc_id_for_link(derived.get("link", ""))
        for segment in derived.get("extractive_segments", []):
            for sec, text in _sections(segment.get("content", "")):
                passages.append({"doc_id": doc_id, "section": sec,
                                 "version": meta.get("version"),
                                 "effective_from": meta.get("effective_from"),
                                 "title": meta.get("title") or derived.get("title", ""),
                                 "text": text})
    return passages[:top_k]
