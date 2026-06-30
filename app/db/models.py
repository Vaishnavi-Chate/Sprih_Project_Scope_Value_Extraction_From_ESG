import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    filename: Mapped[str] = mapped_column(String(512), index=True)
    storage_path: Mapped[str] = mapped_column(String(1024))
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    text_chars: Mapped[int] = mapped_column(Integer, default=0)
    extraction_method: Mapped[str] = mapped_column(String(128), default="text")
    document_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    extractions: Mapped[list["Extraction"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    traces: Mapped[list["Trace"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class Extraction(Base):
    __tablename__ = "extractions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id"), index=True)
    experiment_name: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(64), default="completed", index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    scope_1_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_1_unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_1_raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope_1_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    scope_2_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_2_unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_2_raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope_2_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    scope_3_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_3_unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_3_raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope_3_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    final_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    document: Mapped[Document] = relationship(back_populates="extractions")
    traces: Mapped[list["Trace"]] = relationship(back_populates="extraction")


class Trace(Base):
    __tablename__ = "traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("documents.id"), nullable=True, index=True)
    extraction_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("extractions.id"), nullable=True, index=True)
    experiment_name: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(64), default="completed")
    model: Mapped[str] = mapped_column(String(256), default="heuristic")
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_chunks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    token_input: Mapped[int] = mapped_column(Integer, default=0)
    token_output: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    final_output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    document: Mapped[Document | None] = relationship(back_populates="traces")
    extraction: Mapped[Extraction | None] = relationship(back_populates="traces")


class ExperimentRecord(Base):
    __tablename__ = "experiments"

    name: Mapped[str] = mapped_column(String(128), primary_key=True)
    description: Mapped[str] = mapped_column(Text)
    config: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class GroundTruth(Base):
    __tablename__ = "ground_truth"
    __table_args__ = (UniqueConstraint("filename", name="uq_ground_truth_filename"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    filename: Mapped[str] = mapped_column(String(512), index=True)
    source_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope_1_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_1_unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_2_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_2_unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_3_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scope_3_unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    experiment_name: Mapped[str] = mapped_column(String(128), index=True)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    metrics: Mapped[dict] = mapped_column(JSON)
    per_document: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

