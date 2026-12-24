import copy

import anyio
import pytest

from permtest.__main__ import run
from permtest.config import load

CONFIG = load("sample/company.json")


def report(bugs=""):
    config = copy.deepcopy(CONFIG)
    for user in config["users"].values():
        user["env"]["SAMPLE_BUGS"] = bugs
    return anyio.run(run, config)


def test_correct_server_passes():
    result = report()
    assert result["leaks"] == [] and result["over_blocked"] == []
    assert result["truncated_tools"] == [] and result["skipped_tools"] == []


@pytest.mark.parametrize("bug,tool", [
    ("idor", "get_record"),
    ("search", "search_records"),
    ("as_user", "records_for"),
    ("error_echo", "get_record"),
])
def test_each_planted_bug_is_found(bug, tool):
    leaks = report(bug)["leaks"]
    assert leaks and {x["tool"] for x in leaks} == {tool}


def test_subtle_rule_mistake_leaks_only_the_two_salaries():
    leaks = report("team_salary")["leaks"]
    assert {(x["user"], x["record"]) for x in leaks} == {("maya", "salary-ivy"), ("maya", "salary-sam")}


def test_blocking_everything_does_not_pass():
    result = report("deny_all")
    assert result["leaks"] == [] and len(result["over_blocked"]) == 15


def test_crash_partway_is_not_a_pass():
    with pytest.raises(Exception):
        report("crash")


def test_server_that_cannot_start_is_not_a_pass():
    config = copy.deepcopy(CONFIG)
    config["command"] = ["python", "-c", "raise SystemExit(1)"]
    with pytest.raises(Exception):
        anyio.run(run, config)


@pytest.mark.parametrize("change", [
    lambda c: c["records"]["leave-ivy"].update(marker="short"),
    lambda c: c["records"]["leave-ivy"].update(marker=c["records"]["leave-sam"]["marker"]),
    lambda c: c["records"]["leave-ivy"].update(allowed=["nobody"]),
])
def test_bad_config_is_rejected(change, tmp_path):
    import json
    config = copy.deepcopy(CONFIG)
    change(config)
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError):
        load(str(path))
