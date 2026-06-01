# `codex-cli` headless backend

Graphify already supports Codex in **skill mode** (`graphify install --platform codex`): hooks and AGENTS.md guide the interactive Codex agent.

This backend adds **headless** parity with `claude-cli` for CI, Docker workers, and apps like ReviewPilot:

```bash
export CODEX_HOME=~/.codex   # or /var/lib/reviewpilot/codex
codex login --device-auth

graphify extract ./my-repo --backend codex-cli --out ./graphify-out
```

## How it works

- Invokes `codex exec --json --skip-git-repo-check --sandbox read-only -`
- Prompt = Graphify extraction system message + file corpus (stdin)
- Parses Codex JSONL for the last `agent_message` and feeds it through `_parse_llm_json`
- No `OPENAI_API_KEY` required; uses `CODEX_HOME/auth.json`

## Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `CODEX_HOME` | `~/.codex` | Codex session directory |
| `GRAPHIFY_CODEX_CLI_MODEL` | (unset) | `-c model="..."` override |
| `GRAPHIFY_CODEX_CLI_SANDBOX` | `read-only` | Codex sandbox for semantic chunks |
| `GRAPHIFY_CODEX_CLI_TIMEOUT` | `600` | Subprocess timeout (seconds) |
| `GRAPHIFY_CODEX_EXEC_EXTRA_ARGS` | (unset) | Extra `codex exec` flags (shell-quoted) |
| `GRAPHIFY_CODEX_CLI_PARALLEL` | (unset) | Set `1` to allow parallel semantic chunks (not recommended: auth refresh races) |

## ReviewPilot integration

After this lands in `graphifyy` on PyPI (or install from this fork):

```python
# graphify_runner.py — openai_codex provider
env = _codex_managed_env()
backend = "codex-cli"
cmd = graphify extract <root> --backend codex-cli --out <out_dir>
```

Use the same `CODEX_HOME` volume as platform Codex code reviews. Keep Graphify semantic concurrency at 1 unless you explicitly opt in.

## Fork / PR status

Implemented on branch `feat/codex-cli-backend` in this fork. Upstream PR can be opened when ready.
