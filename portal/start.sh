#!/bin/bash
cd "$(dirname "$0")"
export PORT=${PORT:-5000}
gunicorn -w 1 -b 0.0.0.0:$PORT "app:create_app()"
