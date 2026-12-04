#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env ]]; then echo 'Missing .env: first run scripts/provision.sh or copy .env.example'; exit 1; fi
if [[ ! -x .venv/bin/python ]]; then echo 'Missing .venv: run the Python environment setup from README.md'; exit 1; fi

PYTHON="$ROOT_DIR/.venv/bin/python"
PIDS=()
cleanup(){ for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT INT TERM
"$PYTHON" -m src.agent_server --agent riesgos & PIDS+=("$!")
"$PYTHON" -m src.agent_server --agent cumplimiento & PIDS+=("$!")
"$PYTHON" -m src.agent_server --agent finanzas & PIDS+=("$!")
echo 'Opening http://127.0.0.1:8000 — Ctrl+C stops all 4 servers'
"$PYTHON" -m uvicorn src.web:app --host 127.0.0.1 --port 8000
