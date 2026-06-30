from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.db.models import Document, Extraction, Trace
from app.db.session import get_db
from app.schemas.emissions import DocumentRow, ExtractionResponse
from app.services.extraction import ExtractionService, payload_from_extraction

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=list[DocumentRow])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentRow]:
    documents = db.query(Document).order_by(Document.created_at.desc()).all()
    rows: list[DocumentRow] = []
    for document in documents:
        extraction = (
            db.query(Extraction)
            .filter(Extraction.document_id == document.id)
            .order_by(Extraction.created_at.desc())
            .first()
        )
        trace = None
        if extraction:
            trace = (
                db.query(Trace)
                .filter(Trace.extraction_id == extraction.id)
                .order_by(Trace.created_at.desc())
                .first()
            )
        rows.append(document_row(document, extraction, trace))
    return rows


@router.post("/upload", response_model=ExtractionResponse)
async def upload_document(
    file: UploadFile = File(...),
    experiment: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ExtractionResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF uploads are supported.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")
    service = ExtractionService()
    return service.process_upload(db, file.filename, content, experiment)


@router.get("/{document_id}", response_model=DocumentRow)
def get_document(document_id: str, db: Session = Depends(get_db)) -> DocumentRow:
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    extraction = (
        db.query(Extraction)
        .filter(Extraction.document_id == document.id)
        .order_by(Extraction.created_at.desc())
        .first()
    )
    trace = None
    if extraction:
        trace = (
            db.query(Trace)
            .filter(Trace.extraction_id == extraction.id)
            .order_by(Trace.created_at.desc())
            .first()
        )
    return document_row(document, extraction, trace)


def document_row(document: Document, extraction: Extraction | None, trace: Trace | None) -> DocumentRow:
    payload = payload_from_extraction(extraction) if extraction else None
    display = payload.as_display_dict() if payload else {"scope_1": "NA", "scope_2": "NA", "scope_3": "NA"}
    return DocumentRow(
        document_id=document.id,
        extraction_id=extraction.id if extraction else None,
        trace_id=trace.id if trace else None,
        filename=document.filename,
        status=extraction.status if extraction else "uploaded",
        experiment_name=extraction.experiment_name if extraction else None,
        scope_1=display["scope_1"],
        scope_2=display["scope_2"],
        scope_3=display["scope_3"],
        created_at=document.created_at.isoformat(),
        error=extraction.error if extraction else None,
    )

