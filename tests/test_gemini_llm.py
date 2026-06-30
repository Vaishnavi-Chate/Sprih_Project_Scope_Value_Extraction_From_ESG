from app.schemas.emissions import ExtractionPayload
from app.services.llm import coerce_payload, extract_gemini_text, fill_missing_scopes, heuristic_extract, parse_json_object
 
 
def test_extract_gemini_text_reads_first_text_part() -> None:
    response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": '{"scope_1": {"value": "10", "unit": "tCO2e", "raw_text": "Scope 1 10", "confidence": 0.9}}'
                        }
                    ]
                }
            }
        ]
    }
 
    assert '"scope_1"' in extract_gemini_text(response)
 
 
def test_parse_json_object_ignores_markdown_fence() -> None:
    result = parse_json_object(
        """```json
        {"scope_1": {"value": null, "unit": null, "raw_text": null, "confidence": 0.0}}
        ```"""
    )
 
    assert result["scope_1"]["value"] is None
 
 
def test_fill_missing_scopes_recovers_explicit_chunk_values() -> None:
    llm_payload = ExtractionPayload()
    fallback_payload = heuristic_extract(
        """
        GHG Emissions by Scope
        Scope 1 MT CO2e 3,527,153
        Scope 2 market-based MT CO2e 151,926
        Scope 3 MT CO2e 22,529,796
        """
    )
 
    result = fill_missing_scopes(llm_payload, fallback_payload)
 
    assert result.scope_1.value == "3,527,153"
    assert result.scope_2.value == "151,926"
    assert result.scope_3.value == "22,529,796"
 
 
def test_coerce_payload_accepts_common_gemini_key_variants() -> None:
    result = coerce_payload(
        {
            "scopes": {
                "Scope 1 Emissions": {"value": "100", "unit": "tCO2e"},
                "scope2": {"value": "200", "unit": "tCO2e"},
                "scope_3_emissions": {"value": "300", "unit": "tCO2e"},
            }
        }
    )
 
    assert result.scope_1.value == "100"
    assert result.scope_2.value == "200"
    assert result.scope_3.value == "300"
 
 