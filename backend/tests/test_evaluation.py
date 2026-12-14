from services.evaluation import run_evaluation, FIXTURES


def test_evaluation_report():
    report = run_evaluation()
    assert report["sample_size"] == len(FIXTURES)
    assert 0 <= report["retrieval_recall_at_3"] <= 1
    assert 0 <= report["unsupported_claim_rate"] <= 1
    assert report["citation_validity"] == 1.0


def test_measurements_respond_to_missing_retrieval(monkeypatch):
    monkeypatch.setattr("services.evaluation.rank_passages", lambda *args, **kwargs: [])
    result = run_evaluation()
    assert result["retrieval_recall_at_3"] == 0
    assert result["citation_count"] == 0
    assert result["citation_validity"] is None
    assert result["evidence_attribution_accuracy"] is None
    assert result["classification_accuracy"] < 0.5
