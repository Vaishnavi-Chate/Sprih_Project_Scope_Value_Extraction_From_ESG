from pathlib import Path

from app.db.session import SessionLocal
from app.db.models import EvaluationRun


def main() -> None:
    output_path = Path("evaluation/generated_trend_report.md")
    with SessionLocal() as db:
        runs = db.query(EvaluationRun).order_by(EvaluationRun.created_at.asc()).all()

    lines = [
        "# Generated Evaluation Trend",
        "",
        "| Created | Experiment | Samples | Availability F1 | Numeric Accuracy | Hallucination Rate | Main Score |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for run in runs:
        metrics = run.metrics
        lines.append(
            "| {created} | {experiment} | {samples} | {availability} | {numeric} | {hallucination} | {main} |".format(
                created=run.created_at.isoformat(),
                experiment=run.experiment_name,
                samples=run.sample_count,
                availability=metrics.get("availability_f1", "NA"),
                numeric=metrics.get("numeric_accuracy_5pct", "NA"),
                hallucination=metrics.get("hallucination_rate", "NA"),
                main=metrics.get("exact_or_numeric_match", "NA"),
            )
        )

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()

