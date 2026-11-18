from services.evaluation import run_evaluation, FIXTURES


def test_evaluation_report():
    report = run_evaluation()
    assert report["sample_size"] == len(FIXTURES)
    assert 0 <= report["retrieval_recall_at_3"] <= 1
    assert 0 <= report["unsupported_claim_rate"] <= 1
    assert report["citation_validity"] == 1.0
