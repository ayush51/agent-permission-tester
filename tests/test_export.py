"""The dashboard data must match what the tester finds now."""
import json

from permtest.export import OUT, build


def states(data):
    return {bugs: {u: {r: c["state"] for r, c in row.items()} for u, row in g["cells"].items()}
            for bugs, g in data["grids"].items()}


def test_published_grid_is_not_stale():
    # If this fails, run: uv run python -m permtest.export
    assert states(json.loads(OUT.read_text())) == states(build())
