from pathlib import Path

from app.core.experiments import EXPERIMENTS
from app.db.init_db import init_database
from app.db.session import SessionLocal
from app.services.evaluation import run_evaluation
from app.services.extraction import ExtractionService


def main() -> None:
    init_database()
    pdf_dir = Path("ESG_Reports")
    pdfs = sorted(pdf_dir.glob("*.pdf"))
    if not pdfs:
        raise SystemExit(f"No PDFs found in {pdf_dir}")

    service = ExtractionService()
    with SessionLocal() as db:
        for experiment_name in EXPERIMENTS:
            print(f"\n=== Running {experiment_name} ===")
            for pdf in pdfs:
                print(f"Processing {pdf.name}")
                result = service.process_existing_pdf(db, pdf, experiment_name)
                print(f"  {result.status}: {result.display}")

            evaluation = run_evaluation(db, experiment_name)
            print(f"Evaluation metrics for {experiment_name}: {evaluation.metrics}")


if __name__ == "__main__":
    main()

