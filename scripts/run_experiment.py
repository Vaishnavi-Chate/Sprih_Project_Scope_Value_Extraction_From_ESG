import argparse
from pathlib import Path

from app.db.init_db import init_database
from app.db.session import SessionLocal
from app.services.evaluation import run_evaluation
from app.services.extraction import ExtractionService


def main() -> None:
    parser = argparse.ArgumentParser(description="Process a directory of ESG PDFs and run evaluation.")
    parser.add_argument("--experiment", default="prompt_v3", help="Experiment name, e.g. prompt_v1/prompt_v2/prompt_v3")
    parser.add_argument("--pdf-dir", default="ESG_Reports", help="Directory containing PDFs")
    parser.add_argument("--skip-eval", action="store_true", help="Only ingest PDFs")
    args = parser.parse_args()

    init_database()
    pdf_dir = Path(args.pdf_dir)
    pdfs = sorted(pdf_dir.glob("*.pdf"))
    if not pdfs:
        raise SystemExit(f"No PDFs found in {pdf_dir}")

    service = ExtractionService()
    with SessionLocal() as db:
        for pdf in pdfs:
            print(f"Processing {pdf.name} with {args.experiment}")
            result = service.process_existing_pdf(db, pdf, args.experiment)
            print(f"  {result.status}: {result.display}")

        if not args.skip_eval:
            evaluation = run_evaluation(db, args.experiment)
            print(f"Evaluation {evaluation.id}: {evaluation.metrics}")


if __name__ == "__main__":
    main()

