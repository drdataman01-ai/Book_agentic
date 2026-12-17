"""Reading a search_codes result, however the MCP client wrapped it."""
import json


def matches(response) -> tuple[str, list]:
    """(query, matches) from a search_codes result."""
    if isinstance(response, dict):
        for key in ("structuredContent", "structured_content", "result"):
            if isinstance(response.get(key), dict):
                return matches(response[key])
        if "matches" in response:
            return response.get("query", ""), response["matches"]
        for item in response.get("content") or []:
            text = item.get("text") if isinstance(item, dict) else getattr(item, "text", None)
            if text:
                try:
                    return matches(json.loads(text))
                except ValueError:
                    pass
    return "", []


def summarize(response) -> str:
    """What a tool returned, small enough to keep: the codes, or the response itself, cut short."""
    q, m = matches(response)
    if m:
        return ",".join(x["code"] for x in m)
    blob = response.get("structuredContent", response) if isinstance(response, dict) else response
    return json.dumps(blob, sort_keys=True, default=str)[:200]
