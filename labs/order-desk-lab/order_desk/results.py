"""Read a tool result the way the model sees it: ADK's {"result": ...} or an MCP CallToolResult."""
import json


def unwrap(r):
    if isinstance(r, dict) and "content" in r and "isError" in r:
        if r.get("structuredContent"):
            r = r["structuredContent"]
        else:
            texts = [c.get("text", "") for c in r["content"] if c.get("type") == "text"]
            try:
                r = json.loads(texts[0]) if len(texts) == 1 else [json.loads(t) for t in texts]
            except (ValueError, IndexError):
                r = " ".join(texts)
    if isinstance(r, dict) and set(r) == {"result"}:
        r = r["result"]
    if isinstance(r, str):
        try:
            return json.loads(r)
        except ValueError:
            return r
    return r
