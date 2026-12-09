import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "evaluation"))
from grading import number_matches


@pytest.mark.parametrize(
    "expected,text,result",
    [
        (12345, "There were **12,345** tenders", True),
        (12345, "Було 12 345 тендерів у 2025 році", True),
        (12345, "Було 12 345 тендерів", True),
        (12345, "There were 12,346 tenders", False),
        (2025, "In 2025 there were 7 tenders", True),
        (7, "There were 17 tenders", False),
        (15234567890.12, "15.23 billion UAH", True),
        (15234567890.12, "15 234 567 890,12 грн", True),
        (15234567890.12, "15,23 млрд грн", True),
        (15234567890.12, "15.3 billion UAH", False),
        (2.3456, "an average of 2.35 bids", True),
        (2.3456, "an average of 2.4 bids", False),
    ],
)
def test_number_matches(expected, text, result):
    assert number_matches(expected, text) is result
