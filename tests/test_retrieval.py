import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "evaluation"))
from run_retrieval import fuse, ranks


def test_ties_do_not_favour_early_documents():
    first = ranks(np.zeros((400, 100)))[:, 0]
    assert 35 < first.mean() < 65


def test_fusion_ignores_queries_without_keyword_matches():
    dense = np.array([[2, 0, 1]])
    assert fuse(dense, np.zeros((1, 3))).tolist() == dense.tolist()
