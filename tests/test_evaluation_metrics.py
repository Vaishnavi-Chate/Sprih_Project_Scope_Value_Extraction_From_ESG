from app.services.evaluation import ScopePrediction, compare_scope, normalize_number


def test_normalize_number_handles_multipliers() -> None:
    assert normalize_number("16.5 million") == 16_500_000
    assert normalize_number("1,392,137") == 1_392_137


def test_compare_scope_marks_hallucination() -> None:
    result = compare_scope(ScopePrediction(None, None), ScopePrediction("10,000", "tCO2e"))

    assert result["hallucinated"] is True
    assert result["availability_correct"] is False


def test_compare_scope_accepts_5_percent_tolerance() -> None:
    result = compare_scope(ScopePrediction("100,000", "tCO2e"), ScopePrediction("103,000", "tCO2e"))

    assert result["numeric_match_5pct"] is True
    assert result["exact_or_numeric_match"] is True

