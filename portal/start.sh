#!/bin/bash
set -e
cd "$(dirname "$0")"
export PORT=${PORT:-5000}
pip install -q -r requirements.txt
exec gunicorn -w 1 -b 0.0.0.0:$PORT wsgi:app
