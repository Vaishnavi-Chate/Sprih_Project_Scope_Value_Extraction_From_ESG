from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.experiments import EXPERIMENTS
from app.db.models import EvaluationRun, GroundTruth
from app.db.session import get_db
from app.schemas.emissions import EvaluationResponse
from app.services.evaluation import run_evaluation

router = APIRouter(prefix="/api/evaluations", tags=["evaluations"])


@router.post("/run", response_model=EvaluationResponse)
def run_evaluation_endpoint(
    experiment: str = Query(default="prompt_v3"),
    db: Session = Depends(get_db),
) -> EvaluationResponse:
    evaluation = run_evaluation(db, experiment)
    return evaluation_response(evaluation)


@router.post("/run-all", response_model=list[EvaluationResponse])
def run_all_evaluations_endpoint(db: Session = Depends(get_db)) -> list[EvaluationResponse]:
    runs = [run_evaluation(db, experiment_name) for experiment_name in EXPERIMENTS]
    return [evaluation_response(run) for run in runs]


@router.get("", response_model=list[EvaluationResponse])
def list_evaluations(db: Session = Depends(get_db)) -> list[EvaluationResponse]:
    runs = db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(50).all()
    return [evaluation_response(run) for run in runs]


@router.get("/ground-truth")
def list_ground_truth(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.query(GroundTruth).order_by(GroundTruth.filename.asc()).all()
    return [
        {
            "filename": row.filename,
            "scope_1": {"value": row.scope_1_value, "unit": row.scope_1_unit},
            "scope_2": {"value": row.scope_2_value, "unit": row.scope_2_unit},
            "scope_3": {"value": row.scope_3_value, "unit": row.scope_3_unit},
            "source_note": row.source_note,
        }
        for row in rows
    ]


@router.get("/experiments")
def list_experiments() -> list[dict]:
    return [
        {
            "name": experiment.name,
            "description": experiment.description,
            "chunk_size": experiment.chunk_size,
            "chunk_overlap": experiment.chunk_overlap,
            "top_k": experiment.top_k,
        }
        for experiment in EXPERIMENTS.values()
    ]


@router.get("/trend")
def evaluation_trend(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.query(EvaluationRun).order_by(EvaluationRun.created_at.asc()).all()
    return [
        {
            "id": row.id,
            "experiment_name": row.experiment_name,
            "created_at": row.created_at.isoformat(),
            "sample_count": row.sample_count,
            "availability_f1": row.metrics.get("availability_f1"),
            "numeric_accuracy_5pct": row.metrics.get("numeric_accuracy_5pct"),
            "hallucination_rate": row.metrics.get("hallucination_rate"),
            "exact_or_numeric_match": row.metrics.get("exact_or_numeric_match"),
        }
        for row in rows
    ]


def evaluation_response(run: EvaluationRun) -> EvaluationResponse:
    return EvaluationResponse(
        id=run.id,
        experiment_name=run.experiment_name,
        sample_count=run.sample_count,
        metrics=run.metrics,
        per_document=run.per_document,
        created_at=run.created_at.isoformat(),
    )
