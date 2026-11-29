#!/bin/sh
set -eu
cd "$(dirname "$0")"
python -m pytest -q --ignore=test_repro094.py --ignore=test_cli096.py --ignore=test_resources092.py
python -m pytest -q test_cli096.py test_resources092.py
python -m pytest -q test_repro094.py
