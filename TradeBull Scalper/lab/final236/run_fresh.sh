#!/bin/bash
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
echo "=== engine236 fresh ==="
$PY -u engine236.py fresh09 fresh10 fresh11
echo "=== baseline230 fresh ==="
$PY -u baseline230.py fresh09 fresh10 fresh11
echo "=== baseline234 fresh ==="
$PY -u baseline234.py fresh09 fresh10 fresh11
echo "FRESH PIPELINE DONE"
