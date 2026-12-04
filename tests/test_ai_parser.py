from datetime import date
from classwire_analytics.ai_parser import validate, candidate

ROW = dict(course_code="SYN101", course_name="Fictional Computing", section_code="SYN1A",
           faculty_id="FAC1", room_id="R1", delivery_mode="in_person", start_time="08:00", end_time="09:00")
SOURCE = " | ".join(ROW.values())

def test_literal_extraction_passes_and_candidate_retains_evidence():
    assert validate(ROW, SOURCE) == []
    report = dict(row=ROW, issues=[], source_sha256="a", source_text=SOURCE)
    result = candidate(report, date(2026, 1, 1))
    assert result == candidate(report, date(2026, 1, 1))
    assert result["bulletins"][0]["records"][0]["payload"]["ai_evidence"] == report

def test_hallucinations_missing_and_invalid_times_are_rejected():
    assert "unsupported_room_id" in validate({**ROW, "room_id": "R999"}, SOURCE)
    assert "missing_faculty_id" in validate({**ROW, "faculty_id": ""}, SOURCE)
    changed = {**ROW, "end_time": "08:00"}
    assert "invalid_time" in validate(changed, SOURCE)
    assert validate({}, SOURCE) == ["unexpected_fields"]

def test_candidate_matches_ingestion_contract():
    from classwire_analytics.ingestion import validate_batch
    report = dict(row=ROW, issues=[], source_sha256="a", source_text=SOURCE)
    batch = candidate(report, date(2026, 1, 1))
    assert validate_batch(batch)["batch_id"] == batch["batch_id"]
