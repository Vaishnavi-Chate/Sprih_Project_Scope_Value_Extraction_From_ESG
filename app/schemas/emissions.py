from pydantic import BaseModel, Field


class ScopeValue(BaseModel):
    value: str | None = None
    unit: str | None = None
    raw_text: str | None = None
    confidence: float = 0.0

    @property
    def display(self) -> str:
        if not self.value:
            return "NA"
        return f"{self.value} {self.unit}".strip() if self.unit else self.value


class ExtractionPayload(BaseModel):
    scope_1: ScopeValue = Field(default_factory=ScopeValue)
    scope_2: ScopeValue = Field(default_factory=ScopeValue)
    scope_3: ScopeValue = Field(default_factory=ScopeValue)

    def as_display_dict(self) -> dict[str, str]:
        return {
            "scope_1": self.scope_1.display,
            "scope_2": self.scope_2.display,
            "scope_3": self.scope_3.display,
        }


class DocumentRow(BaseModel):
    document_id: str
    extraction_id: str | None = None
    trace_id: str | None = None
    filename: str
    status: str
    experiment_name: str | None = None
    scope_1: str = "NA"
    scope_2: str = "NA"
    scope_3: str = "NA"
    created_at: str
    error: str | None = None


class ExtractionResponse(BaseModel):
    document_id: str
    extraction_id: str
    trace_id: str
    filename: str
    status: str
    experiment_name: str
    result: ExtractionPayload
    display: dict[str, str]
    error: str | None = None


class EvaluationResponse(BaseModel):
    id: str
    experiment_name: str
    sample_count: int
    metrics: dict
    per_document: list
    created_at: str

