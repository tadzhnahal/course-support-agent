import json
import sys

import pytest

from eval import run


@pytest.mark.parametrize("reason, expected", [
    ("api_error", 1),
    ("stop", 3)
])
def test_eval_stop(tmp_path, monkeypatch, reason, expected):
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps([
        {"id": "test", "category": "test"}
    ]))

    output = tmp_path / "result.jsonl"

    monkeypatch.setattr(run, "CASES_PATH", cases)
    monkeypatch.setattr(sys, "argv", [
        "eval.run", "--repeats", "3", "--output", str(output)
    ])
    monkeypatch.setattr(
        run.subprocess, "check_output", lambda *args, **kwargs: "test-commit"
    )

    def fake_run_case(case, attempt):
        return {
            "id": case["id"],
            "category": case["category"],
            "attempt": attempt,
            "passed": False,
            "usage": {"total_tokens": 0},
            "seconds": 0.1,
            "turns": [{"stop_reason": reason}]
        }

    monkeypatch.setattr(run, "run_case", fake_run_case)

    run.main()

    summary = json.loads(
        output.with_suffix(".summary.json").read_text()
    )

    assert summary["total"] == expected
    assert summary["complete"] == (reason != "api_error")

    if reason == "api_error":
        assert summary["abort_reason"] == "api_error"
