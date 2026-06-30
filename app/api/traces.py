from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import Trace
from app.db.session import get_db

router = APIRouter(prefix="/api/traces", tags=["traces"])


@router.get("/{trace_id}")
def get_trace(trace_id: str, db: Session = Depends(get_db)) -> dict:
    trace = db.get(Trace, trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found.")
    return {
        "id": trace.id,
        "document_id": trace.document_id,
        "extraction_id": trace.extraction_id,
        "experiment_name": trace.experiment_name,
        "status": trace.status,
        "model": trace.model,
        "prompt": trace.prompt,
        "retrieved_chunks": trace.retrieved_chunks or [],
        "token_input": trace.token_input,
        "token_output": trace.token_output,
        "latency_ms": trace.latency_ms,
        "cost_usd": trace.cost_usd,
        "final_output": trace.final_output,
        "error": trace.error,
        "created_at": trace.created_at.isoformat(),
    }


@router.get("")
def list_traces(db: Session = Depends(get_db)) -> list[dict]:
    traces = db.query(Trace).order_by(Trace.created_at.desc()).limit(100).all()
    return [
        {
            "id": trace.id,
            "document_id": trace.document_id,
            "extraction_id": trace.extraction_id,
            "experiment_name": trace.experiment_name,
            "status": trace.status,
            "model": trace.model,
            "latency_ms": trace.latency_ms,
            "cost_usd": trace.cost_usd,
            "created_at": trace.created_at.isoformat(),
        }
        for trace in traces
    ]

