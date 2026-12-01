import hashlib
import json
import os
import subprocess
import sys
from datetime import date, datetime, timezone
from html.parser import HTMLParser

import pytest

from classwire_analytics.generator import Config, FIELDS, SCENARIOS, _json_bytes, generate


def config(**overrides):
    values = {"seed": 42, "start_date": date(2026, 1, 5), "end_date": date(2026, 1, 7),
              "generated_at": datetime(2026, 1, 1, tzinfo=timezone.utc), "rows_per_day": 4}
    return Config(**(values | overrides))


class Cells(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = []

    def handle_data(self, data):
        self.values.append(data)


def decode(payload, source_format):
    if source_format == "json_table":
        return payload["cells"]
    if source_format == "plain_text":
        return dict(zip(FIELDS, payload["text"].split("\t"), strict=True))
    parser = Cells()
    parser.feed(payload["html"])
    return dict(zip(FIELDS, parser.values, strict=True))


def test_generation_is_byte_reproducible_and_changes_with_seed():
    batch, manifest = generate(config())
    assert _json_bytes((batch, manifest)) == _json_bytes(generate(config()))
    assert batch["batch_id"] != generate(config(seed=43))[0]["batch_id"]
    assert manifest["batch_sha256"] == hashlib.sha256(_json_bytes(batch)).hexdigest()
    assert manifest["synthetic"] is True


def test_envelope_ids_and_three_source_formats_are_valid():
    batch, manifest = generate(config())
    assert batch["schema_version"] == "1.0"
    assert batch["generated_at"] == "2026-01-01T00:00:00Z"
    assert len({b["bulletin_id"] for b in batch["bulletins"]}) == len(batch["bulletins"])
    assert len({(b["source_id"], b["teaching_date"], b["revision"]) for b in batch["bulletins"]}) == len(batch["bulletins"])
    normal = [b for b in batch["bulletins"] if b["revision"] == 1]
    assert [b["source_format"] for b in normal] == ["json_table", "html_table", "plain_text"]
    for bulletin in normal:
        assert len({r["row_id"] for r in bulletin["records"]}) == 4
        for record in bulletin["records"]:
            row = decode(record["payload"], bulletin["source_format"])
            assert set(row) == set(FIELDS)
            assert row["course_code"] and row["start_time"] < row["end_time"]
    assert manifest["row_count"] == sum(len(b["records"]) for b in batch["bulletins"])


def test_scenarios_have_real_distinct_defects_and_full_snapshot_revisions():
    batch, manifest = generate(config())
    by_id = {b["bulletin_id"]: b for b in batch["bulletins"]}
    scenarios = {entry["scenario"]: by_id[entry["bulletin_id"]]
                 for entry in manifest["expected_scenarios"] if entry["scenario"] != "normal"}
    assert set(scenarios) == set(SCENARIOS)
    for name, bulletin in scenarios.items():
        assert bulletin["teaching_date"] == "2026-01-05"
        assert bulletin["revision"] > 1
        if name != "empty":
            assert bulletin["records"]
    assert len(scenarios["revision"]["records"]) == 3
    assert scenarios["revision"]["records"][0]["payload"]["cells"]["room_id"] == "ROOM-999"
    assert scenarios["missing_code"]["records"][0]["payload"]["cells"]["course_code"] == ""
    invalid = scenarios["invalid_time"]["records"][0]["payload"]["cells"]
    assert invalid["start_time"] == invalid["end_time"]
    duplicates = scenarios["duplicate"]["records"]
    assert duplicates[0]["row_id"] != duplicates[-1]["row_id"]
    assert duplicates[0]["payload"] == duplicates[-1]["payload"]
    assert scenarios["parse_error"]["records"][0]["payload"]["cells"] == "not-an-object"
    assert scenarios["empty"]["records"] == []
    assert [entry["scenario"] for entry in manifest["expected_scenarios"]].count("normal") == 3


@pytest.mark.parametrize("overrides", [
    {"start_date": date(2026, 1, 8)},
    {"end_date": date(2028, 1, 1)},
    {"generated_at": datetime(2026, 1, 1)},
    {"rows_per_day": 1}, {"rows_per_day": 51},
    {"scenarios": ("unknown",)}, {"scenarios": ("empty", "empty")},
])
def test_invalid_configuration_is_rejected(overrides):
    with pytest.raises(ValueError):
        config(**overrides)


def test_cli_writes_separate_files_and_refuses_existing_directory(tmp_path):
    output = tmp_path / "batch"
    command = [sys.executable, "-m", "classwire_analytics.generator", "--seed", "7",
               "--start-date", "2026-01-05", "--end-date", "2026-01-07",
               "--generated-at", "2026-01-01T00:00:00Z", "--output", str(output)]
    environment = {**os.environ, "POSTGRES_HOST": "unreachable.invalid"}
    first = subprocess.run(command, capture_output=True, text=True, env=environment, check=False)
    assert first.returncode == 0, first.stderr
    original = (output / "batch.json").read_bytes()
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["batch_sha256"] == hashlib.sha256(original).hexdigest()
    second = subprocess.run(command, capture_output=True, text=True, env=environment, check=False)
    assert second.returncode == 1
    assert (output / "batch.json").read_bytes() == original


def test_cli_supports_normal_only_scenario(tmp_path):
    output = tmp_path / "clean"
    command = [sys.executable, "-m", "classwire_analytics.generator", "--seed", "8",
               "--start-date", "2026-01-05", "--end-date", "2026-01-05",
               "--generated-at", "2026-01-01T05:00:00+05:00", "--scenarios", "--output", str(output)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    batch = json.loads((output / "batch.json").read_text())
    assert len(batch["bulletins"]) == 1
    assert batch["generated_at"] == "2026-01-01T00:00:00Z"


def test_cli_output_is_identical_across_processes_and_scenario_order(tmp_path):
    common = [sys.executable, "-m", "classwire_analytics.generator", "--seed", "42",
              "--start-date", "2026-01-05", "--end-date", "2026-01-07",
              "--generated-at", "2026-01-01T00:00:00Z"]
    for index, scenarios in enumerate((("empty", "revision"), ("revision", "empty"))):
        result = subprocess.run([*common, "--scenarios", *scenarios, "--output", str(tmp_path / str(index))],
                                env={**os.environ, "PYTHONHASHSEED": str(index)},
                                capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stderr
    for filename in ("batch.json", "manifest.json"):
        assert (tmp_path / "0" / filename).read_bytes() == (tmp_path / "1" / filename).read_bytes()
