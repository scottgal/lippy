#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHONPATH=workers:research:scripts .venv/bin/python -m unittest discover -s Tests -p 'test_*.py'
dotnet build lippy.slnx -c Release
dotnet test Tests/Tests.csproj -c Release --no-build
