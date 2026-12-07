from action.sarkar_os import evaluate_kcc_scheme_queries, match_schemes, redact_pii, score_transcript
from datasets.aikosh_adapter import KCCRecord, load_kcc_slice, select_stratified_records
from sensing.drishti_pulse import analyze_frames, generate_synthetic_video
from sensing.khet_swarm import analyze_audio, generate_synthetic_audio


def test_synthetic_rppg_returns_real_metrics():
    metrics = analyze_frames(generate_synthetic_video(duration_s=8, bpm=72), fps=30)
    assert 60 <= metrics.bpm <= 84
    assert metrics.sample_count == 240
    assert 0 <= metrics.signal_quality <= 1


def test_khet_classifier_distinguishes_reference_signals():
    pest = analyze_audio(generate_synthetic_audio(pest=True))
    clear = analyze_audio(generate_synthetic_audio(pest=False))
    assert pest.pest_probability > clear.pest_probability


def test_local_redaction_masks_sensitive_identifiers():
    result = redact_pii("Aadhaar 1234 5678 9012, phone 9876543210, IFSC SBIN0001234")
    assert "1234 5678 9012" not in result.redacted_text
    assert "9876543210" not in result.redacted_text
    assert result.external_call_safe is True
    assert len(result.entities) >= 3


def test_scheme_matcher_handles_up_profile():
    results = match_schemes({"state": "Uttar Pradesh", "girl_child": True, "annual_income": 180000, "farmer": True, "accident": True})
    assert any(item["id"] == "kanya-sumangala-up" and item["eligible"] for item in results)
    assert any(item["id"] == "up-farmer-accident" and item["eligible"] for item in results)


def test_scam_risk_detects_otp_pressure():
    result = score_transcript("Urgent KYC: share your OTP 123456 or account will be blocked")
    assert result["risk_level"] == "high"
    assert result["risk_score"] >= 55


def test_kcc_fallback_is_deterministic_and_sanitized():
    first = load_kcc_slice(limit=5, api_key="")
    second = load_kcc_slice(limit=5, api_key="")
    assert first.source == second.source == "synthetic_fallback"
    assert [item.to_dict() for item in first.records] == [item.to_dict() for item in second.records]
    assert all("9876543210" not in item.query + item.answer for item in first.records)


def test_kcc_selection_prioritizes_up_districts():
    records = [
        KCCRecord("other", "Pune", "Maharashtra", "cotton", "kharif", "q", "a"),
        KCCRecord("up", "Lucknow", "Uttar Pradesh", "wheat", "rabi", "q", "a"),
    ]
    assert select_stratified_records(records, limit=1)[0].district == "Lucknow"


def test_kcc_scheme_evaluation_finds_all_smoke_topics():
    result = evaluate_kcc_scheme_queries(load_kcc_slice(limit=64, api_key=""))
    assert result["by_topic"]["pm-kisan"]["queries"] >= 1
    assert result["by_topic"]["crop-insurance"]["queries"] >= 1
    assert result["by_topic"]["state-subsidy"]["queries"] >= 1
