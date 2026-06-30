

from app.services.llm import heuristic_extract
 
 
def test_heuristic_extracts_scope_rows() -> None:
    text = """
    GHG emissions table
    Total Scope 1 emissions tonnes CO2e 12,500 11,900
    Total Scope 2 emissions tonnes CO2e 8,300 8,100
    Total Scope 3 emissions tonnes CO2e 145,000 140,000
    """
 
    result = heuristic_extract(text)
 
    assert result.scope_1.value == "12,500"
    assert result.scope_2.value == "8,300"
    assert result.scope_3.value == "145,000"
 
 
def test_heuristic_returns_na_for_targets() -> None:
    text = """
    By 2030, reduce Scope 1 and 2 greenhouse gas emissions by 36 percent from a 2020 baseline.
    Scope 3 emissions are under review and will be reported later.
    """
 
    result = heuristic_extract(text)
 
    assert result.scope_1.value is None
    assert result.scope_2.value is None
    assert result.scope_3.value is None
 
 
def test_heuristic_extracts_colon_scope_rows() -> None:
    text = """
    Environment table
    Total scope 1: direct emissions CO2e, metric tons 18,469 17,111
    Total scope 2: indirect emissions CO2e, metric tons 93,933 89,100
    Total scope 3: employees travel CO2e, metric tons 15,714 14,700
    """
 
    result = heuristic_extract(text)
 
    assert result.scope_1.value == "18,469"
    assert result.scope_2.value == "93,933"
    assert result.scope_3.value == "15,714"
    assert result.scope_1.unit == "CO2e, metric tons"
 
 
def test_heuristic_does_not_split_combined_scope_1_2_total() -> None:
    text = """
    Greenhouse gas emissions, metric tons CO2e
    Total Scope 1+2 120,000
    Scope 2 59,176 metric tons CO2e
    """
 
    result = heuristic_extract(text)
 
    assert result.scope_1.value is None
    assert result.scope_2.value == "59,176"
 
 