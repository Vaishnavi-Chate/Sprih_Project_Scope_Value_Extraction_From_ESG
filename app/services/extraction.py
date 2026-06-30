import time
from pathlib import Path
 
from sqlalchemy.orm import Session
 
from app.core.config import get_settings
from app.core.experiments import get_experiment
from app.db.models import Document, Extraction, Trace
from app.schemas.emissions import ExtractionPayload, ExtractionResponse
from app.services.chunker import chunk_pages
from app.services.llm import ExtractionLLM, LLMExtractionResult
from app.services.pdf_extractor import PDFTextExtractor
from app.services.storage import BlobStorage, StoredBlob
from app.services.tracing import extraction_span, set_span_attribute
from app.services.vector_store import VectorStore
 
 
class ExtractionService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.storage = BlobStorage()
        self.pdf_extractor = PDFTextExtractor()
        self.vector_store = VectorStore()
        self.llm = ExtractionLLM()
 
    def process_upload(self, db: Session, filename: str, content: bytes, experiment_name: str | None) -> ExtractionResponse:
        blob = self.storage.save_pdf_bytes(filename, content)
        return self._process_blob(db, blob, experiment_name)
 
    def process_existing_pdf(self, db: Session, path: Path, experiment_name: str | None) -> ExtractionResponse:
        blob = self.storage.import_pdf_path(path)
        return self._process_blob(db, blob, experiment_name)
 
    def _process_blob(self, db: Session, blob: StoredBlob, experiment_name: str | None) -> ExtractionResponse:
        experiment = get_experiment(experiment_name or self.settings.default_experiment)
        trace_id = None
        document = Document(
            filename=blob.filename,
            storage_path=str(blob.path),
            content_hash=blob.content_hash,
            document_metadata={"source": "upload"},
        )
        db.add(document)
        db.commit()
        db.refresh(document)
 
        start = time.perf_counter()
        extraction = Extraction(
            document_id=document.id,
            experiment_name=experiment.name,
            status="processing",
            final_json=ExtractionPayload().model_dump(),
        )
        db.add(extraction)
        db.commit()
        db.refresh(extraction)
 
        trace_id = self._new_trace_id()
        with extraction_span(trace_id, document.filename, experiment.name) as span:
            try:
                text_result = self.pdf_extractor.extract(blob.path)
                document.page_count = text_result.page_count
                document.text_chars = text_result.text_chars
                document.extraction_method = text_result.method_summary
                set_span_attribute(span, "document.page_count", text_result.page_count)
                set_span_attribute(span, "document.text_chars", text_result.text_chars)
 
                chunks = chunk_pages(text_result.pages, experiment.chunk_size, experiment.chunk_overlap)
                self.vector_store.ensure_collection()
                self.vector_store.upsert_chunks(document.id, document.filename, chunks)
                retrieved = self.vector_store.retrieve(document.id, experiment.query, experiment.top_k)
                llm_result = self.llm.extract(retrieved, experiment)
 
                extraction.status = "completed"
                apply_payload_to_extraction(extraction, llm_result.payload)
                extraction.final_json = llm_result.payload.model_dump()
                latency_ms = int((time.perf_counter() - start) * 1000)
 
                trace = Trace(
                    id=trace_id,
                    document_id=document.id,
                    extraction_id=extraction.id,
                    experiment_name=experiment.name,
                    status="completed",
                    model=llm_result.model,
                    prompt=llm_result.prompt,
                    retrieved_chunks=[chunk.as_trace_payload() for chunk in retrieved],
                    token_input=llm_result.token_input,
                    token_output=llm_result.token_output,
                    latency_ms=latency_ms,
                    cost_usd=llm_result.cost_usd,
                    final_output=trace_final_output(llm_result),
                )
                db.add(trace)
                db.commit()
 
                set_span_attribute(span, "rag.chunk_count", len(chunks))
                set_span_attribute(span, "rag.retrieved_count", len(retrieved))
                set_span_attribute(span, "llm.model", llm_result.model)
                set_span_attribute(span, "llm.token_input", llm_result.token_input)
                set_span_attribute(span, "llm.token_output", llm_result.token_output)
                set_span_attribute(span, "extraction.status", "completed")
                return response_from_models(document, extraction, trace_id)
 
            except Exception as exc:
                latency_ms = int((time.perf_counter() - start) * 1000)
                extraction.status = "failed"
                extraction.error = str(exc)
                payload = ExtractionPayload()
                extraction.final_json = payload.model_dump()
                trace = Trace(
                    id=trace_id,
                    document_id=document.id,
                    extraction_id=extraction.id,
                    experiment_name=experiment.name,
                    status="failed",
                    model="none",
                    latency_ms=latency_ms,
                    final_output=payload.model_dump(),
                    error=str(exc),
                )
                db.add(trace)
                db.commit()
                set_span_attribute(span, "extraction.status", "failed")
                set_span_attribute(span, "extraction.error", str(exc))
                return response_from_models(document, extraction, trace_id)
 
    @staticmethod
    def _new_trace_id() -> str:
        from app.db.models import new_id
 
        return new_id()
 
 
def apply_payload_to_extraction(extraction: Extraction, payload: ExtractionPayload) -> None:
    for scope_name in ("scope_1", "scope_2", "scope_3"):
        scope = getattr(payload, scope_name)
        setattr(extraction, f"{scope_name}_value", scope.value)
        setattr(extraction, f"{scope_name}_unit", scope.unit)
        setattr(extraction, f"{scope_name}_raw_text", scope.raw_text)
        setattr(extraction, f"{scope_name}_confidence", scope.confidence)
 
 
def payload_from_extraction(extraction: Extraction) -> ExtractionPayload:
    return ExtractionPayload(
        scope_1={
            "value": extraction.scope_1_value,
            "unit": extraction.scope_1_unit,
            "raw_text": extraction.scope_1_raw_text,
            "confidence": extraction.scope_1_confidence or 0.0,
        },
        scope_2={
            "value": extraction.scope_2_value,
            "unit": extraction.scope_2_unit,
            "raw_text": extraction.scope_2_raw_text,
            "confidence": extraction.scope_2_confidence or 0.0,
        },
        scope_3={
            "value": extraction.scope_3_value,
            "unit": extraction.scope_3_unit,
            "raw_text": extraction.scope_3_raw_text,
            "confidence": extraction.scope_3_confidence or 0.0,
        },
    )
 
 
def trace_final_output(llm_result: LLMExtractionResult) -> dict:
    output = llm_result.payload.model_dump()
    output["_llm_audit"] = llm_result.raw_response
    return output
 
 
def response_from_models(document: Document, extraction: Extraction, trace_id: str) -> ExtractionResponse:
    payload = payload_from_extraction(extraction)
    return ExtractionResponse(
        document_id=document.id,
        extraction_id=extraction.id,
        trace_id=trace_id,
        filename=document.filename,
        status=extraction.status,
        experiment_name=extraction.experiment_name,
        result=payload,
        display=payload.as_display_dict(),
        error=extraction.error,
    )
 
 