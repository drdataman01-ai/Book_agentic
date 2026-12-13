"""OpenTelemetry for the replay: every run's spans to a local file, and optionally to Cloud Trace.

ADK emits a span for each agent run, model call and tool call. This module
adds an exporter that writes each finished span as one JSON line to
runs/spans.jsonl, which dashboard.py reads, and, with cloud=True, ADK's own
exporter to Cloud Trace (needs `pip install -r requirements-cloud.txt` and
application-default credentials).
"""
import json
from pathlib import Path

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult


class JsonlSpanExporter(SpanExporter):
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans: list[ReadableSpan]) -> SpanExportResult:
        with open(self.path, "a") as f:
            for s in spans:
                attrs = {k: v for k, v in (s.attributes or {}).items()
                         if isinstance(v, (str, int, float, bool)) and len(str(v)) < 300}
                f.write(json.dumps({
                    "name": s.name, "trace_id": f"{s.context.trace_id:032x}",
                    "span_id": f"{s.context.span_id:016x}",
                    "parent_id": f"{s.parent.span_id:016x}" if s.parent else None,
                    "start": s.start_time / 1e9, "end": s.end_time / 1e9,
                    "ms": round((s.end_time - s.start_time) / 1e6, 1), "attributes": attrs}) + "\n")
        return SpanExportResult.SUCCESS


def setup_tracing(path: Path, cloud: bool = False) -> None:
    from google.adk.telemetry.setup import OTelHooks, maybe_set_otel_providers
    hooks = [OTelHooks(span_processors=[SimpleSpanProcessor(JsonlSpanExporter(path))])]
    if cloud:
        from google.adk.telemetry.google_cloud import get_gcp_exporters
        hooks.append(get_gcp_exporters(enable_cloud_tracing=True))
    maybe_set_otel_providers(hooks)
