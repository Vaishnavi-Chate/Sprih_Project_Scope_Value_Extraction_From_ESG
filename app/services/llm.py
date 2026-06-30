import json
import re
from dataclasses import dataclass
from typing import Any
 
from app.core.config import Settings, get_settings
from app.core.experiments import ExperimentConfig
from app.schemas.emissions import ExtractionPayload, ScopeValue
from app.services.vector_store import RetrievedChunk
 
 
GEMINI_SYSTEM_INSTRUCTION = (
    "You extract emissions data as strict JSON. Return exactly one JSON object, "
    "with null for missing values. Do not guess and do not add markdown."
)
 
 
@dataclass(frozen=True)
class LLMExtractionResult:
    payload: ExtractionPayload
    model: str
    prompt: str
    token_input: int
    token_output: int
    cost_usd: float
    raw_response: dict[str, Any]
 
 
@dataclass(frozen=True)
class GeminiGenerationResult:
    text: str
    token_input: int
    token_output: int
    request_url: str
    request_body: dict[str, Any]
    raw_response: dict[str, Any]
 
 
class ExtractionLLM:
    def __init__(self) -> None:
        self.settings = get_settings()
 
    def extract(self, chunks: list[RetrievedChunk], experiment: ExperimentConfig) -> LLMExtractionResult:
        prompt = build_prompt(chunks, experiment)
        provider = self.settings.llm_provider.lower()
        if provider in {"gemini", "google"}:
            return self._extract_gemini(prompt, chunks)
        if provider == "heuristic":
            return self._extract_heuristic(prompt, chunks)
        raise RuntimeError(
            f"Unsupported LLM provider '{self.settings.llm_provider}'. "
            "Set LLM_PROVIDER=gemini for Gemini 2.5 Flash or LLM_PROVIDER=heuristic for offline fallback."
        )
 
    def _extract_gemini(self, prompt: str, chunks: list[RetrievedChunk]) -> LLMExtractionResult:
        runner = GeminiRunner(self.settings)
        result = runner.generate(prompt)
        raw = parse_json_object(result.text)
        llm_payload = coerce_payload(raw)
        fallback_payload = heuristic_extract(chunk_context(chunks))
        payload = fill_missing_scopes(llm_payload, fallback_payload)
        raw_response = {
            "provider": "gemini",
            "request_url": result.request_url,
            "request_body": result.request_body,
            "response_text": result.text,
            "response_json": result.raw_response,
            "parsed_json": raw,
            "llm_payload": llm_payload.model_dump(),
            "deterministic_recovery": fallback_payload.model_dump(),
            "recovery_applied": payload != llm_payload,
            "final_output": payload.model_dump(),
        }
        return LLMExtractionResult(
            payload=payload,
            model=self.settings.gemini_model,
            prompt=prompt,
            token_input=result.token_input,
            token_output=result.token_output,
            cost_usd=gemini_cost_usd(result.token_input, result.token_output, self.settings),
            raw_response=raw_response,
        )
 
    @staticmethod
    def _extract_heuristic(prompt: str, chunks: list[RetrievedChunk]) -> LLMExtractionResult:
        context = chunk_context(chunks)
        payload = heuristic_extract(context)
        raw = payload.model_dump()
        return LLMExtractionResult(
            payload=payload,
            model="local-heuristic-extractor",
            prompt=prompt,
            token_input=estimate_tokens(prompt),
            token_output=estimate_tokens(json.dumps(raw)),
            cost_usd=0.0,
            raw_response=raw,
        )
 
 
class GeminiRunner:
    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.gemini_api_key.strip().strip("\"'")
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini.")
        self.base_url = settings.gemini_base_url.rstrip("/")
        self.model_name = settings.gemini_model
        self.max_output_tokens = settings.gemini_max_output_tokens
        self.temperature = settings.gemini_temperature
        self.top_p = settings.gemini_top_p
        self.timeout_seconds = settings.request_timeout_seconds
 
    def generate(self, prompt: str) -> GeminiGenerationResult:
        import httpx
 
        request_url = self._generate_content_url()
        request_body = self._request_body(prompt)
        response = httpx.post(
            request_url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            json=request_body,
            timeout=self.timeout_seconds,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Gemini API request failed ({response.status_code}): {self._error_detail(response)}")
 
        raw_response = response.json()
        text = extract_gemini_text(raw_response)
        if not text:
            block_reason = (
                raw_response.get("promptFeedback", {})
                .get("blockReason", "unknown")
            )
            raise RuntimeError(f"Gemini returned no text. Block reason: {block_reason}")
 
        usage = raw_response.get("usageMetadata") or {}
        token_input = int(usage.get("promptTokenCount") or estimate_tokens(prompt))
        token_output = int(usage.get("candidatesTokenCount") or estimate_tokens(text))
        return GeminiGenerationResult(
            text=text,
            token_input=token_input,
            token_output=token_output,
            request_url=request_url,
            request_body=request_body,
            raw_response=raw_response,
        )
 
    def _generate_content_url(self) -> str:
        model_path = self.model_name if self.model_name.startswith("models/") else f"models/{self.model_name}"
        return f"{self.base_url}/{model_path}:generateContent"
 
    def _request_body(self, prompt: str) -> dict[str, Any]:
        return {
            "systemInstruction": {"parts": [{"text": GEMINI_SYSTEM_INSTRUCTION}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": self.temperature,
                "topP": self.top_p,
                "maxOutputTokens": self.max_output_tokens,
                "responseMimeType": "application/json",
            },
        }
 
    @staticmethod
    def _error_detail(response: Any) -> str:
        try:
            body = response.json()
        except ValueError:
            return response.text[:500]
        detail = body.get("error", {}).get("message") or json.dumps(body)
        return str(detail)[:500]
 
 
def extract_gemini_text(response: dict[str, Any]) -> str:
    candidates = response.get("candidates") or []
    for candidate in candidates:
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        texts = [part.get("text", "") for part in parts if isinstance(part, dict)]
        text = "\n".join(part for part in texts if part).strip()
        if text:
            return text
    return ""
 
 
def gemini_cost_usd(token_input: int, token_output: int, settings: Settings) -> float:
    input_cost = token_input / 1_000_000 * settings.gemini_input_cost_per_million
    output_cost = token_output / 1_000_000 * settings.gemini_output_cost_per_million
    return round(input_cost + output_cost, 8)
 
 
def chunk_context(chunks: list[RetrievedChunk]) -> str:
    return "\n\n".join(chunk.text for chunk in chunks)
 
 
def fill_missing_scopes(primary: ExtractionPayload, fallback: ExtractionPayload) -> ExtractionPayload:
    merged = primary.model_copy(deep=True)
    for scope_name in ("scope_1", "scope_2", "scope_3"):
        primary_scope = getattr(merged, scope_name)
        fallback_scope = getattr(fallback, scope_name)
        if not primary_scope.value and fallback_scope.value:
            setattr(merged, scope_name, fallback_scope)
            continue
        if primary_scope.value and fallback_scope.value and equivalent_number(primary_scope.value, fallback_scope.value):
            if not primary_scope.unit and fallback_scope.unit:
                primary_scope.unit = fallback_scope.unit
            if not primary_scope.raw_text and fallback_scope.raw_text:
                primary_scope.raw_text = fallback_scope.raw_text
            primary_scope.confidence = max(primary_scope.confidence, fallback_scope.confidence)
    return merged
 
 
def equivalent_number(left: str, right: str) -> bool:
    return normalize_numeric_text(left) == normalize_numeric_text(right)
 
 
def normalize_numeric_text(value: str) -> str:
    return re.sub(r"[^0-9.]", "", value)
 
 
def build_prompt(chunks: list[RetrievedChunk], experiment: ExperimentConfig) -> str:
    context_blocks = []
    for index, chunk in enumerate(chunks, start=1):
        context_blocks.append(
            f"[chunk {index}; pages {chunk.page_start}-{chunk.page_end}; score {chunk.score:.4f}]\n{chunk.text}"
        )
    context = "\n\n---\n\n".join(context_blocks)
    return f"""
Task: Extract Scope 1, Scope 2, and Scope 3 emissions from the ESG report context.
 
Experiment instructions:
{experiment.prompt_instructions}
 
Return only this exact JSON shape:
{{
  "scope_1": {{"value": "number or null", "unit": "unit or null", "raw_text": "evidence or null", "confidence": 0.0}},
  "scope_2": {{"value": "number or null", "unit": "unit or null", "raw_text": "evidence or null", "confidence": 0.0}},
  "scope_3": {{"value": "number or null", "unit": "unit or null", "raw_text": "evidence or null", "confidence": 0.0}}
}}
 
Rules:
- Return a valid JSON object only. Do not wrap it in markdown.
- Do not infer a value from goals, targets, percentages, avoided emissions, or intensity metrics.
- If a row gives total Scope 1+2 only, do not split it; return NA for missing individual scopes.
- If only a narrative description exists without a numeric emission amount, return NA.
- Keep the original unit from the report.
 
Context:
{context}
""".strip()
 
 
def parse_json_object(content: str) -> dict[str, Any]:
    try:
        value = json.loads(content)
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        cleaned = content.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            return {}
        try:
            value = json.loads(match.group(0))
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            return {}
 
 
def coerce_payload(raw: dict[str, Any]) -> ExtractionPayload:
    scope_source = raw.get("scopes") if isinstance(raw.get("scopes"), dict) else raw
    return ExtractionPayload(
        scope_1=coerce_scope(scope_raw_value(scope_source, 1)),
        scope_2=coerce_scope(scope_raw_value(scope_source, 2)),
        scope_3=coerce_scope(scope_raw_value(scope_source, 3)),
    )
 
 
def scope_raw_value(raw: dict[str, Any], scope_number: int) -> object:
    expected = {
        f"scope_{scope_number}",
        f"scope {scope_number}",
        f"scope{scope_number}",
        f"scope_{scope_number}_emissions",
        f"scope {scope_number} emissions",
        f"scope{scope_number}emissions",
    }
    for key, value in raw.items():
        normalized_key = re.sub(r"[^a-z0-9]+", " ", str(key).lower()).strip()
        compact_key = normalized_key.replace(" ", "")
        if normalized_key in expected or compact_key in expected:
            return value
    return None
 
 
def coerce_scope(raw: object) -> ScopeValue:
    if not isinstance(raw, dict):
        return ScopeValue()
    value = raw.get("value")
    if isinstance(value, str) and value.strip().upper() in {"", "NA", "N/A", "NULL", "NONE"}:
        value = None
    unit = raw.get("unit")
    if isinstance(unit, str) and unit.strip().upper() in {"", "NA", "N/A", "NULL", "NONE"}:
        unit = None
    confidence = raw.get("confidence") or 0.0
    try:
        confidence_float = max(0.0, min(float(confidence), 1.0))
    except (TypeError, ValueError):
        confidence_float = 0.0
    return ScopeValue(
        value=str(value).strip() if value is not None else None,
        unit=str(unit).strip() if unit is not None else None,
        raw_text=str(raw.get("raw_text") or raw.get("evidence") or "").strip() or None,
        confidence=confidence_float,
    )
 
 
NUMBER_RE = re.compile(r"(?<![A-Za-z])(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?:\s*(?:million|thousand))?", re.I)
UNIT_RE = re.compile(
    r"(CO2e,\s*metric\s+tons|million\s+MT\s+CO2e|thousand\s+metric\s+tons\s+CO2e|"
    r"metric\s+tons\s+CO2e|metric\s+tonnes\s+CO2e|Metric\s+Tons\s+CO2e|"
    r"MT\s*CO2e|Mt-CO2e|t\s*CO2e|tCO2e|tonnes\s+CO2e|tons\s+CO2e|"
    r"CO2e\s*\(?metric\s+tons\)?|tonnes|metric\s+tons|metric\s+tonnes)",
    re.I,
)
BAD_CONTEXT_RE = re.compile(r"\b(target|goal|reduce|reduction|intensity|avoided|offset|percentage|%)\b", re.I)
COMBINED_SCOPE_RE = re.compile(
    r"\bscope\s*1\s*(?:\+|&|and|\/)\s*(?:scope\s*)?2\b|"
    r"\bscope\s*2\s*(?:\+|&|and|\/)\s*(?:scope\s*)?1\b",
    re.I,
)
 
 
def heuristic_extract(text: str) -> ExtractionPayload:
    normalized = normalize_extraction_text(text)
    return ExtractionPayload(
        scope_1=extract_scope(normalized, 1),
        scope_2=extract_scope(normalized, 2),
        scope_3=extract_scope(normalized, 3),
    )
 
 
def normalize_extraction_text(text: str) -> str:
    replacements = {
        "COÃ¢â€šâ€š": "CO2",
        "C0Ã¢â€šâ€š": "CO2",
        "CO2 equivalent": "CO2e",
        "carbon dioxide equivalent": "CO2e",
        "CO₂e": "CO2e",
        "CO₂": "CO2",
        "\u2019": "'",
        "\u2013": "-",
        "\u2014": "-",
    }
    replacements.update(
        {
            "CO\u00e2\u201a\u201a": "CO2",
            "C0\u00e2\u201a\u201a": "CO2",
            "CO\u00c3\u00a2\u00e2\u20ac\u0161\u00e2\u20ac\u0161": "CO2",
            "C0\u00c3\u00a2\u00e2\u20ac\u0161\u00e2\u20ac\u0161": "CO2",
        }
    )
    for source, target in replacements.items():
        text = text.replace(source, target)
    text = re.sub(r"[ \t]+", " ", text)
    return text
 
 
def extract_scope(text: str, scope_number: int) -> ScopeValue:
    label = re.compile(rf"\b(?:total\s+)?scope\s*{scope_number}\b(?:\s*[:\-\u2013])?", re.I)
    candidates: list[tuple[float, ScopeValue]] = []
    for match in label.finditer(text):
        window_start = max(0, match.start() - 180)
        window_end = min(len(text), match.end() + 380)
        window = text[window_start:window_end]
        if is_combined_scope_label(text, match.start(), match.end(), scope_number):
            continue
        after_label = text[match.end() : window_end]
        candidate = value_from_window(after_label, window, scope_number)
        if candidate.value:
            candidates.append((score_candidate(window, scope_number, candidate), candidate))
 
    if not candidates:
        return ScopeValue()
    candidates.sort(key=lambda item: item[0], reverse=True)
    score, best = candidates[0]
    if score < 0.25:
        return ScopeValue()
    best.confidence = round(min(score, 0.95), 2)
    return best
 
 
def value_from_window(after_label: str, window: str, scope_number: int) -> ScopeValue:
    numbers = list(NUMBER_RE.finditer(after_label))
    unit = find_unit(window)
    for number_match in numbers[:8]:
        value = number_match.group(0).strip()
        if has_intervening_other_scope(after_label[: number_match.start()], scope_number):
            continue
        if should_skip_number(value, after_label, number_match.start(), scope_number):
            continue
        local = after_label[max(0, number_match.start() - 120) : number_match.end() + 160]
        local_unit = find_unit(local) or unit
        if not local_unit and "co2" not in local.lower():
            continue
        return ScopeValue(
            value=value,
            unit=normalize_unit(local_unit or "CO2e"),
            raw_text=clean_evidence(local if has_scope_label(local, scope_number) else window),
            confidence=0.5,
        )
    return ScopeValue()
 
 
def is_combined_scope_label(text: str, start: int, end: int, scope_number: int) -> bool:
    if scope_number == 3:
        return False
    local = text[max(0, start - 40) : min(len(text), end + 40)]
    return bool(COMBINED_SCOPE_RE.search(local))
 
 
def has_scope_label(text: str, scope_number: int) -> bool:
    return bool(re.search(rf"\bscope\s*{scope_number}\b", text, re.I))
 
 
def has_intervening_other_scope(text: str, scope_number: int) -> bool:
    return bool(re.search(rf"\bscope\s*(?!{scope_number}\b)[123]\b", text, re.I))
 
 
def should_skip_number(value: str, text: str, position: int, scope_number: int) -> bool:
    compact = value.replace(",", "").strip().lower()
    compact = compact.replace(" million", "").replace(" thousand", "")
    try:
        numeric = float(compact)
    except ValueError:
        return True
    if numeric in {1.0, 2.0, 3.0, float(scope_number)}:
        return True
    if 1900 <= numeric <= 2100:
        return True
    local = text[max(0, position - 20) : position + len(value) + 20]
    if "%" in local:
        return True
    return False
 
 
def find_unit(text: str) -> str | None:
    match = UNIT_RE.search(text)
    return normalize_unit(match.group(0)) if match else None
 
 
def normalize_unit(unit: str) -> str:
    unit = re.sub(r"\s+", " ", unit.strip())
    unit = unit.replace("Mt-CO2e", "Mt-CO2e")
    unit = unit.replace("MTCO2e", "MT CO2e")
    return unit
 
 
def score_candidate(window: str, scope_number: int, candidate: ScopeValue) -> float:
    lower = window.lower()
    score = 0.35
    if f"total scope {scope_number}" in lower or f"total scope {scope_number}:" in lower:
        score += 0.3
    if "emission" in lower or "ghg" in lower:
        score += 0.2
    if candidate.unit:
        score += 0.15
    if re.search(r"\b20(2[3-9]|3[0-9])\b", lower):
        score += 0.05
    if BAD_CONTEXT_RE.search(window) and f"total scope {scope_number}" not in lower:
        score -= 0.3
    if "scope 1 and 2" in lower or "scope 1&2" in lower:
        score -= 0.25
    return score
 
 
def clean_evidence(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text[:500]
 
 
def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)
 
 