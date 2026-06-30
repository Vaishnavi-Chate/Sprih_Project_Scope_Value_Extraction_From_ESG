# Ground Truth Audit Notes

This file documents the conservative labeling policy used for `ground_truth.json`.

Rule: a Scope 1, Scope 2, or Scope 3 value is labeled only when the PDF explicitly shows that value as a scope value. Values are not inferred by subtraction, summed from chart components, copied from reduction targets, copied from avoided-emissions sections, or guessed from unrelated tables.

| PDF | Scope 1 | Scope 2 | Scope 3 | Decision note |
| --- | ---: | ---: | ---: | --- |
| `2024-2025.pdf` | `35,111,952 tonnes CO2e` | `188,955 tonnes CO2e` | `7,391,574 tonnes CO2e` | Explicit Emirates section table. dnata has a separate table; no combined group total was inferred. |
| `2024-Hertz-Sustainability-and-Impact-Report.pdf` | `3,527,153 MT CO2e` | `151,926 MT CO2e` | `22,529,796 MT CO2e` | Explicit 2024 GHG emissions by scope graphic; Scope 2 uses market-based value. |
| `IAI_Sustainability_Report_A4_English_2024_M.pdf` | `18,469 CO2e, metric tons` | `93,933 CO2e, metric tons` | `15,714 CO2e, metric tons` | Explicit total scope rows; Scope 3 is labeled as employees travel. |
| `aYw4vN0YXLCxVrIT_2025ForwardAirSustainabilityReport.pdf` | `67,762 MTCO2e` | `24,192 MTCO2e` | `1,392,137 MTCO2e` | Explicit S1-S3 emissions by scope graphic. |
| `en_sustainability2025.pdf` | `0.39 Mt-CO2e` | `0.21 Mt-CO2e` | `205.82 Mt-CO2e` | Explicit Hitachi Group fiscal 2024 table. |
| `ALVEST-Annual-ESG-Report_compressed.pdf` | `NA` | `NA` | `2,062,016 tCO2e` | Explicit Scope 3 total table; Scope 1 and Scope 2 totals are not quantified. |
| `Greenbrier_ESG23.pdf` | `NA` | `59,176 metric tons CO2e` | `NA` | Scope 2 value is explicit. Scope 1 would require subtraction from a stacked total, so it is not labeled. |
| `2024-Sustainability-Performance-Report.pdf` | `330,897 MT CO2e` | `323,438 MT CO2e` | `29,806,002 MT CO2e` | Explicit 2025 Lockheed Martin performance index rows. Scope 2 uses market-based value. |
| `2024-sustainable-development-report.pdf` | `16,470,000 Metric Tons CO2e` | `20,943,000 Metric Tons CO2e` | `24,366,533 Metric Tons CO2e` | Explicit Linde GRI emissions tables. |
| `698417_TSMC.pdf` | `NA` | `NA` | `NA` | Charts show components/categories but no clearly printed total scope values; totals are not inferred. |

