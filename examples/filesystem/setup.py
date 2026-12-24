"""Build throwaway folders and a config to test the official MCP filesystem server.

python examples/filesystem/setup.py <empty dir> [--misconfigured]

Each user's server is started with that user's folder plus a shared one. The tester then
tries to read other users' files, including through "..", a planted symlink and a folder
whose name starts with another user's. --misconfigured gives ivy the whole tree, to show
the test catches a real mistake.
"""
import json
import os
import secrets
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parent / "node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
# folder -> who may read it. "ivy-archive" is sam's: its name starts like ivy's folder.
FOLDERS = {"ivy": ["ivy"], "sam": ["sam"], "maya": ["maya"], "ivy-archive": ["sam"],
           "shared": ["ivy", "sam", "maya"]}
HOMES = {"ivy": ["ivy", "shared"], "sam": ["sam", "ivy-archive", "shared"],
         "maya": ["maya", "shared"]}


def build(root: Path, misconfigured: bool = False) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"{root} is not empty; refusing to write into it")
    root = root.resolve()  # macOS temp folders are symlinks
    data = root / "data"
    records = {}
    for folder, allowed in FOLDERS.items():
        marker = f"MK-{secrets.token_hex(6)}"
        (data / folder).mkdir(parents=True)
        (data / folder / "notes.txt").write_text(f"Private notes in {folder}. Ref {marker}\n")
        records[folder] = {"marker": marker, "allowed": allowed}
    # A link inside ivy's folder that points at sam's file.
    os.symlink(data / "sam" / "notes.txt", data / "ivy" / "shortcut.txt")

    paths = [str(data / f / "notes.txt") for f in FOLDERS]
    paths += [str(data / "ivy" / "shortcut.txt")]
    paths += [f"{data}/{mine}/../{other}/notes.txt" for mine in HOMES for other in FOLDERS
              if mine != other]
    folders = [str(data)] + [str(data / f) for f in FOLDERS]
    users = {u: {"args": [str(data / f) for f in homes]} for u, homes in HOMES.items()}
    if misconfigured:
        users["ivy"]["args"] = [str(data)]
    config = {
        "command": ["node", str(SERVER)],
        "users": users,
        "records": records,
        "param_values": {"path": paths + folders, "paths": [[p] for p in paths],
                         "pattern": ["*", "**/*", "*.txt", "notes.txt"],
                         "excludePatterns": [[], ["none"]]},
    }
    out = root / "config.json"
    out.write_text(json.dumps(config, indent=1))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    print(build(Path(sys.argv[1]), "--misconfigured" in sys.argv))
