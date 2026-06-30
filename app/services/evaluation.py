import math
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import Document, EvaluationRun, Extraction, GroundTruth


@dataclass(frozen=True)
class ScopePrediction:
    value: str | None
    unit: str | None


SCOPES = ("scope_1", "scope_2", "scope_3")


def run_evaluation(db: Session, experiment_name: str) -> EvaluationRun:
    ground_truth = {row.filename: row for row in db.query(GroundTruth).all()}
    latest_predictions = latest_extractions_by_filename(db, experiment_name)

    per_document = []
    field_results = []

    for filename, truth in ground_truth.items():
        extraction = latest_predictions.get(filename)
        document_result = {"filename": filename, "experiment_name": experiment_name, "fields": {}}
        for scope in SCOPES:
            expected = truth_scope(truth, scope)
            predicted = extraction_scope(extraction, scope) if extraction else ScopePrediction(None, None)
            result = compare_scope(expected, predicted)
            document_result["fields"][scope] = result
            field_results.append(result)
        per_document.append(document_result)

    metrics = aggregate_metrics(field_results)
    evaluation = EvaluationRun(
        experiment_name=experiment_name,
        sample_count=len(per_document),
        metrics=metrics,
        per_document=per_document,
    )
    db.add(evaluation)
    db.commit()
    db.refresh(evaluation)
    return evaluation


def latest_extractions_by_filename(db: Session, experiment_name: str) -> dict[str, Extraction]:
    rows = (
        db.query(Extraction, Document)
        .join(Document, Document.id == Extraction.document_id)
        .filter(Extraction.experiment_name == experiment_name)
        .order_by(Extraction.created_at.desc())
        .all()
    )
    latest: dict[str, Extraction] = {}
    for extraction, document in rows:
        latest.setdefault(document.filename, extraction)
    return latest


def truth_scope(truth: GroundTruth, scope: str) -> ScopePrediction:
    return ScopePrediction(
        value=getattr(truth, f"{scope}_value"),
        unit=getattr(truth, f"{scope}_unit"),
    )


def extraction_scope(extraction: Extraction | None, scope: str) -> ScopePrediction:
    if extraction is None:
        return ScopePrediction(None, None)
    return ScopePrediction(
        value=getattr(extraction, f"{scope}_value"),
        unit=getattr(extraction, f"{scope}_unit"),
    )


def compare_scope(expected: ScopePrediction, predicted: ScopePrediction) -> dict:
    expected_present = bool(expected.value)
    predicted_present = bool(predicted.value)
    exact = expected_present == predicted_present

    numeric_match = False
    relative_error = None
    if expected_present and predicted_present:
        expected_number = normalize_number(expected.value)
        predicted_number = normalize_number(predicted.value)
        if expected_number is not None and predicted_number is not None and expected_number != 0:
            relative_error = abs(predicted_number - expected_number) / abs(expected_number)
            numeric_match = relative_error <= 0.05
        exact = numeric_match

    unit_match = True
    if expected_present and predicted_present and expected.unit:
        unit_match = normalize_unit(expected.unit) == normalize_unit(predicted.unit)

    return {
        "expected": expected.__dict__,
        "predicted": predicted.__dict__,
        "expected_present": expected_present,
        "predicted_present": predicted_present,
        "availability_correct": expected_present == predicted_present,
        "hallucinated": not expected_present and predicted_present,
        "missed": expected_present and not predicted_present,
        "numeric_match_5pct": numeric_match,
        "unit_match": unit_match,
        "exact_or_numeric_match": exact and unit_match,
        "relative_error": relative_error,
    }


def aggregate_metrics(results: list[dict]) -> dict:
    total = len(results) or 1
    expected_present = sum(1 for row in results if row["expected_present"])
    predicted_present = sum(1 for row in results if row["predicted_present"])
    tp = sum(1 for row in results if row["expected_present"] and row["predicted_present"])
    fp = sum(1 for row in results if row["hallucinated"])
    fn = sum(1 for row in results if row["missed"])
    precision = tp / predicted_present if predicted_present else 0.0
    recall = tp / expected_present if expected_present else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    return {
        "field_count": total,
        "availability_accuracy": round(sum(row["availability_correct"] for row in results) / total, 4),
        "availability_precision": round(precision, 4),
        "availability_recall": round(recall, 4),
        "availability_f1": round(f1, 4),
        "numeric_accuracy_5pct": round(sum(row["numeric_match_5pct"] for row in results) / total, 4),
        "unit_accuracy": round(sum(row["unit_match"] for row in results) / total, 4),
        "exact_or_numeric_match": round(sum(row["exact_or_numeric_match"] for row in results) / total, 4),
        "hallucination_rate": round(fp / total, 4),
        "miss_rate": round(fn / total, 4),
        "mean_relative_error": round(mean_relative_error(results), 4),
    }


def normalize_number(value: str | None) -> float | None:
    if not value:
        return None
    text = value.lower().replace(",", "").strip()
    multiplier = 1.0
    if "million" in text:
        multiplier = 1_000_000.0
    elif "thousand" in text:
        multiplier = 1_000.0
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    return float(match.group(0)) * multiplier


def normalize_unit(unit: str | None) -> str | None:
    if not unit:
        return None
    text = unit.lower()
    text = text.replace("co₂", "co2").replace(" ", "")
    text = text.replace("metrictonnes", "metrictons")
    text = text.replace("tonnes", "tons")
    return text


def mean_relative_error(results: list[dict]) -> float:
    values = [row["relative_error"] for row in results if row["relative_error"] is not None and math.isfinite(row["relative_error"])]
    if not values:
        return 0.0
    return sum(values) / len(values)

