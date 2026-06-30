

from dataclasses import dataclass
 
 
@dataclass(frozen=True)
class ExperimentConfig:
    name: str
    description: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    query: str
    prompt_instructions: str
 
 
BASE_QUERY = (
    "current reporting year Scope 1 Scope 2 Scope 3 greenhouse gas GHG emissions "
    "total emissions tCO2e metric tons CO2e market based location based"
)
 
EXPERIMENTS: dict[str, ExperimentConfig] = {
    "prompt_v1": ExperimentConfig(
        name="prompt_v1",
        description="Baseline prompt, smaller chunks, broad retrieval.",
        chunk_size=1100,
        chunk_overlap=120,
        top_k=5,
        query=BASE_QUERY,
        prompt_instructions=(
            "Extract Scope 1, Scope 2, and Scope 3 emissions from the supplied context. "
            "Return JSON only. Use null if the context does not contain a numeric value."
        ),
    ),
    "prompt_v2": ExperimentConfig(
        name="prompt_v2",
        description="Adds current-year preference and table-row evidence requirements.",
        chunk_size=1600,
        chunk_overlap=220,
        top_k=8,
        query=BASE_QUERY + " annual sustainability performance table total scope emissions",
        prompt_instructions=(
            "Extract the current reporting year Scope 1, Scope 2, and Scope 3 emission totals. "
            "Prefer rows named total Scope 1 emissions, total Scope 2 emissions, and total Scope 3 emissions. "
            "If multiple years appear, choose the newest reporting year in the table. "
            "Return null if a scope is described without a numeric total."
        ),
    ),
    "prompt_v3": ExperimentConfig(
        name="prompt_v3",
        description="Conservative explicit-total extraction with strict null guardrails.",
        chunk_size=2100,
        chunk_overlap=300,
        top_k=10,
        query=BASE_QUERY
        + " total scope emissions latest year emissions by scope gross direct indirect value chain "
        "scope 1 total scope 2 total scope 3 total mtco2e tco2e tonnes carbon dioxide equivalent",
        prompt_instructions=(
            """You are an expert ESG and sustainability report extraction assistant.

        Your task is to extract reported greenhouse gas (GHG) emissions from the provided context.

        The context comes from retrieved chunks of a PDF and may contain:
        - OCR errors
        - Broken tables
        - Random line breaks
        - Partial pages
        - Multiple reporting years
        - Duplicate text
        - Headers and footers

        Always use semantic understanding to reconstruct tables before extracting values.

        -----------------------------
        EXTRACTION RULES
        -----------------------------

        Extract ONLY the following:

        1. Scope 1 emissions
        2. Scope 2 emissions
        3. Scope 3 emissions

        Return ONLY the primary reported emissions inventory.

        Do NOT extract:

        - emission reduction targets
        - net-zero targets
        - percentages
        - intensity metrics
        - forecasts
        - commitments
        - ambitions
        - avoided emissions
        - charts without numeric totals
        - references like "see page 17"

        -----------------------------
        TABLE RECONSTRUCTION
        -----------------------------

        The PDF text may contain broken tables.

        For example, these are equivalent:

        Example A

        Scope 1 emissions
        3,527,153

        Example B

        Scope 1 emissions : 3,527,153

        Example C

        Scope 1

        3,527,153

        Example D

        Scope 1 Emissions

        Metric tons CO2e

        3,527,153

        Treat all of the above as explicit Scope 1 values.

        Do NOT require the number to appear on the same line.

        Associate values with headings using table structure and nearby text.

        Ignore unnecessary line breaks.

        Mentally reconstruct tables before extraction.

        -----------------------------
        MULTIPLE YEARS
        -----------------------------

        If multiple reporting years exist:

        Extract the MOST RECENT reporting year.

        Do not mix values across years.

        -----------------------------
        SCOPE 2 RULE
        -----------------------------

        If both Scope 2 values exist:

        - Market-based
        - Location-based

        Always choose:

        Market-based

        Only use Location-based if Market-based is unavailable.

        -----------------------------
        VALID VALUES
        -----------------------------

        Accept values written as:

        3527153

        3,527,153

        3.53 million

        3527153 metric tons CO2e

        3527153 tCO2e

        3527153 MT CO2e

        Normalize commas but preserve the numeric value.

        -----------------------------
        CONFIDENCE
        -----------------------------

        Confidence:

        1.00
        The value is explicitly present in a table or sentence.

        0.90
        The value is clearly associated with the correct scope after reconstructing a broken table.

        0.70
        The value requires minor interpretation because of OCR formatting.

        0.00
        No explicit value exists.

        -----------------------------
        WHEN TO RETURN NULL
        -----------------------------

        Return null ONLY if:

        - no explicit numeric emissions value exists anywhere in the supplied context
        OR
        - the retrieved text only contains:
            - targets
            - commitments
            - references to another page
            - disclosure descriptions
            - policies

        Before returning null:

        Search the entire context for:

        Scope 1

        Scope 2

        Scope 3

        Greenhouse Gas Emissions

        GHG Emissions

        Gross emissions

        Metric tons CO2e

        tCO2e

        CO₂e

        Every table.

        Only after checking all occurrences should you return null.

        -----------------------------
        EXPLAIN MISSING VALUES
        -----------------------------

        If any scope is null, explain why.

        Examples:

        "Only reduction targets found."

        "Only Scope 1+2 combined target available."

        "Retrieved chunk references emissions table but does not contain the table."

        "No Scope 3 emissions reported."

        -----------------------------
        OUTPUT FORMAT
        -----------------------------

        Return ONLY valid JSON.

        {
        "reporting_year": "<most recent year or null>",
        "scope_1": {
            "value": "<number or null>",
            "unit": "<unit or null>",
            "raw_text": "<exact extracted text or null>",
            "confidence": <0-1>,
            "reason": "<reason if null else empty>"
        },
        "scope_2": {
            "value": "<number or null>",
            "unit": "<unit or null>",
            "basis": "market-based | location-based | unknown | null",
            "raw_text": "<exact extracted text or null>",
            "confidence": <0-1>,
            "reason": "<reason if null else empty>"
        },
        "scope_3": {
            "value": "<number or null>",
            "unit": "<unit or null>",
            "raw_text": "<exact extracted text or null>",
            "confidence": <0-1>,
            "reason": "<reason if null else empty>"
        }
        }

        Do not include markdown.

        Do not explain your reasoning.

        Output only the JSON."""
        ),
    ),
}
 
 
def get_experiment(name: str | None) -> ExperimentConfig:
    if not name:
        return EXPERIMENTS["prompt_v3"]
    return EXPERIMENTS.get(name, EXPERIMENTS["prompt_v3"])
 
 