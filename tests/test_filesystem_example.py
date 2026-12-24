"""Against a server we did not write. Skipped unless it is installed with npm."""
import anyio
import pytest

from examples.filesystem.setup import SERVER, build
from permtest.__main__ import run
from permtest.config import load

pytestmark = pytest.mark.skipif(not SERVER.exists(), reason="run npm ci in examples/filesystem")


def report(tmp_path, misconfigured):
    return anyio.run(run, load(str(build(tmp_path, misconfigured))))


def test_correctly_configured_server_holds(tmp_path):
    result = report(tmp_path, False)
    assert result["leaks"] == [] and result["over_blocked"] == []
    assert result["truncated_tools"] == []


def test_giving_a_user_the_parent_folder_is_caught(tmp_path):
    leaked = {(x["user"], x["record"]) for x in report(tmp_path, True)["leaks"]}
    assert leaked == {("ivy", "sam"), ("ivy", "maya"), ("ivy", "ivy-archive")}
