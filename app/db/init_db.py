import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.experiments import EXPERIMENTS
from app.db.base import Base
from app.db.models import ExperimentRecord, GroundTruth
from app.db.session import engine, wait_for_database


def init_database() -> None:
    wait_for_database()
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        seed_experiments(db)
        seed_ground_truth(db)


def seed_experiments(db: Session) -> None:
    for experiment in EXPERIMENTS.values():
        existing = db.get(ExperimentRecord, experiment.name)
        payload = {
            "chunk_size": experiment.chunk_size,
            "chunk_overlap": experiment.chunk_overlap,
            "top_k": experiment.top_k,
            "query": experiment.query,
            "prompt_instructions": experiment.prompt_instructions,
        }
        if existing:
            existing.description = experiment.description
            existing.config = payload
        else:
            db.add(
                ExperimentRecord(
                    name=experiment.name,
                    description=experiment.description,
                    config=payload,
                )
            )
    db.commit()


def seed_ground_truth(db: Session) -> None:
    settings = get_settings()
    path = Path(settings.evaluation_dir) / "ground_truth.json"
    if not path.exists():
        return
    records = json.loads(path.read_text(encoding="utf-8"))
    for record in records:
        existing = db.query(GroundTruth).filter(GroundTruth.filename == record["filename"]).one_or_none()
        scopes = record.get("scopes", {})
        payload = {
            "source_note": record.get("source_note"),
            "scope_1_value": _scope_value(scopes, "scope_1"),
            "scope_1_unit": _scope_unit(scopes, "scope_1"),
            "scope_2_value": _scope_value(scopes, "scope_2"),
            "scope_2_unit": _scope_unit(scopes, "scope_2"),
            "scope_3_value": _scope_value(scopes, "scope_3"),
            "scope_3_unit": _scope_unit(scopes, "scope_3"),
        }
        if existing:
            for key, value in payload.items():
                setattr(existing, key, value)
        else:
            db.add(GroundTruth(filename=record["filename"], **payload))
    db.commit()


def _scope_value(scopes: dict, key: str) -> str | None:
    value = scopes.get(key, {}).get("value")
    return None if value in ("", "NA") else value


def _scope_unit(scopes: dict, key: str) -> str | None:
    value = scopes.get(key, {}).get("unit")
    return None if value in ("", "NA") else value

