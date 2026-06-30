from contextlib import contextmanager
from typing import Iterator

from app.core.config import get_settings


def configure_tracing() -> None:
    settings = get_settings()
    if not settings.tracing_enabled:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        endpoint = settings.otel_exporter_otlp_endpoint.rstrip("/")
        if not endpoint.endswith("/v1/traces"):
            endpoint = f"{endpoint}/v1/traces"
        provider = TracerProvider(resource=Resource.create({"service.name": settings.otel_service_name}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        trace.set_tracer_provider(provider)
    except Exception:
        return


@contextmanager
def extraction_span(trace_id: str, filename: str, experiment_name: str) -> Iterator[object | None]:
    try:
        from opentelemetry import trace

        tracer = trace.get_tracer("emission-rag")
        with tracer.start_as_current_span("emission_extraction") as span:
            span.set_attribute("app.trace_id", trace_id)
            span.set_attribute("document.filename", filename)
            span.set_attribute("experiment.name", experiment_name)
            yield span
    except Exception:
        yield None


def set_span_attribute(span: object | None, key: str, value: object) -> None:
    if span is None:
        return
    try:
        span.set_attribute(key, value)
    except Exception:
        return

