#!/bin/sh
set -eu
cd "$(dirname "$0")"
./setup-cloud.sh
.venv/bin/python -m pip install -r requirements-web.txt
npm ci
npm run build
.venv/bin/python -m unittest discover -s web -v
exec .venv/bin/python -m uvicorn dashboard:app --port 3000
