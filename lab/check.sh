#!/usr/bin/env bash
# Quick health check before or during the workshop. Changes nothing.
set -uo pipefail
cd "$(dirname "$0")/.."
PROJECT=$(gcloud config get-value project 2>/dev/null)
echo "Project: ${PROJECT:-none}"
[ -f .env ] && echo "✅ .env exists" || echo "❌ No .env: run ./lab/setup.sh"
command -v uv >/dev/null && echo "✅ uv installed" || echo "❌ No uv: run ./lab/setup.sh"
if uv run --frozen python lab/check_model.py 2>/tmp/check_model.err; then
  echo "✅ The model answers"
else
  echo "❌ The model did not answer: $(tail -1 /tmp/check_model.err)"
fi
URL=$(gcloud run services describe sous-chef --region us-central1 --format='value(status.url)' 2>/dev/null)
if [ -n "$URL" ]; then
  curl -fsS "$URL/health" >/dev/null && echo "✅ Cloud Run: $URL" || echo "❌ Cloud Run does not answer: $URL"
else
  echo "ℹ️  No Cloud Run service yet"
fi
