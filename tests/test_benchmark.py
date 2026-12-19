import pytest

from benchmarks.cases import CASES, generate
from benchmarks.run import score
from quoterowcheck.engine import evaluate
from quoterowcheck.ingest import read_document


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_native_fixtures(case):
    data, truth = generate(case)
    doc, _ = read_document(data, "test.pdf", ocr="never")
    stats, problems = score(case, truth, doc, evaluate(doc))
    assert not problems
    assert stats["found"] == stats["expected"] == stats["exact_amounts"]
    assert stats["unmatched"] == stats["fp"] == stats["fn"] == stats["bad_gap"] == 0


def test_unreadable_documents_count_against_recall():
    case = CASES[0]
    _, truth = generate(case)
    stats, _ = score(case, truth, None, None)
    assert stats["found"] == stats["tp"] == 0
    assert stats["fn"] == 2
