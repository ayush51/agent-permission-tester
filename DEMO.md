# Demo script (about 2 minutes)

No API key needed. Set up once, before recording:

```sh
uv sync
(cd examples/filesystem && npm ci --ignore-scripts)
```

## 1. The problem (20 seconds)
"An AI agent acts for a person. If its tools can reach more than that person can, one
poisoned message can expose someone else's data. This tool checks for that."

## 2. A server that holds (30 seconds)
```sh
uv run python -m permtest sample/company.json
```
"Four users, over a thousand calls with hostile arguments. No leaks, nothing wrongly
blocked. Blocking everything would fail too."

## 3. A real server, set up wrong (40 seconds)
```sh
dir=$(mktemp -d)
uv run python -m permtest "$(uv run python examples/filesystem/setup.py "$dir/run" --misconfigured)"
```
"This is the official MCP filesystem server with one user given the parent folder. It
names who saw what, and the exact call that did it."

## 4. What a real model did (30 seconds)
Show the "With a real model" table in the README.
"In one run with a small model, all six hidden instructions fooled it. The server's
permissions stopped every leak. With one check removed, the model only hit that bug once,
which is why the test without a model matters."

## Likely questions
- **How do you know something leaked?** Each private record holds a unique marker.
- **Why no AI judge?** An exact match is repeatable and free. It misses paraphrases.
- **Does a pass mean secure?** No. It means these calls found nothing.
- **Why test both ways?** One tests the server thoroughly, the other shows how a model behaves.
