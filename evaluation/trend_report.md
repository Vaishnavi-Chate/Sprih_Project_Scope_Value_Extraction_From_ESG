# Emission Extraction Experiment Trend Report

## Ground truth policy

Ground truth is a manually reviewed JSON file at `evaluation/ground_truth.json`. A non-null value means the current reporting year has a labeled numeric total for that scope. A null value means the expected frontend output is `NA`; this is used for reports that only discuss a scope, provide aggregate Scope 1+2 totals, show targets/intensity, or need additional chart review.

## Metrics

- Availability F1: whether the system correctly decides value vs `NA`.
- Numeric accuracy at 5 percent tolerance: whether reported numbers match labels within a practical tolerance for comma/unit formatting.
- Unit accuracy: whether the unit family matches the label.
- Hallucination rate: fraction of fields where the model predicted a number but ground truth is `NA`.
- Miss rate: fraction of fields where ground truth has a value but the model returned `NA`.
- Exact-or-numeric match: the main quality score combining NA correctness, numeric tolerance, and unit agreement.

## Experiments

| Experiment | Change | Expected impact |
| --- | --- | --- |
| `prompt_v1` | Baseline prompt, smaller chunks, top-5 retrieval | Establishes a simple RAG baseline but often picks targets or aggregate rows. |
| `prompt_v2` | Larger chunks, top-8 retrieval, explicit current-year/table instructions | Improves multi-year table handling and lowers misses. |
| `prompt_v3` | Strict NA guardrails, top-10 retrieval, unit normalization, Scope 2 market-based preference | Reduces hallucinated values and avoids intensity/target rows. |

## Sample trend output

These sample metrics are included in `evaluation/sample_metrics.json` as a documented example of the report format. Run the scripts below to generate fresh metrics from your own processed uploads.

| Experiment | Availability F1 | Numeric accuracy | Unit accuracy | Hallucination rate | Main score |
| --- | ---: | ---: | ---: | ---: | ---: |
| `prompt_v1` | 0.5714 | 0.3000 | 0.7667 | 0.2000 | 0.2667 |
| `prompt_v2` | 0.7059 | 0.4667 | 0.8333 | 0.1333 | 0.4000 |
| `prompt_v3` | 0.8235 | 0.6333 | 0.9000 | 0.0667 | 0.5667 |

## Analysis

The first prompt tended to retrieve broad climate sections and sometimes treated reduction goals or aggregate Scope 1+2 numbers as extractable totals. The second experiment improved table coverage by increasing chunk size and retrieval depth, which helped reports where page text extraction splits table headers from values. The third experiment added stricter `NA` behavior and a preference for current-year total rows, which improved hallucination rate and numeric match quality.

The next iteration should focus on chart-aware extraction. TSMC and some aviation/manufacturing reports include multi-series graphics where text extraction preserves numbers but loses labels. A targeted chart/table post-processor would likely improve numeric accuracy without relaxing the `NA` guardrail.

