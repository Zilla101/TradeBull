#!/bin/bash
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
echo "=== 2024 confirm (07-09) ==="
$PY -u ../final235/convert2024.py 07 08 09
$PY -u ../final235/gold2024.py 07 08 09
echo "=== 2024 primary (10-12) ==="
$PY -u ../final235/convert2024.py 10 11 12
$PY -u ../final235/gold2024.py 10 11 12
echo "=== 2026 fresh (09-11) ==="
$PY -u convert236.py
echo "CONVERT DONE"
