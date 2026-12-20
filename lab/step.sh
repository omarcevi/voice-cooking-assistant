#!/usr/bin/env bash
# Loads one workshop step. The files have ✏️ gaps for you to fill in from the guide.
# Usage: ./lab/step.sh 3        start step 3 (with gaps)
#        ./lab/step.sh 3 done   load the finished code for step 3 (if you're stuck or fell behind)
set -euo pipefail
cd "$(dirname "$0")/.."
step="${1:-}"; mode="${2:-}"
case "$step" in 1|2|3|4|5) ;; *) echo "Usage: ./lab/step.sh 1|2|3|4|5 [done]"; exit 1 ;; esac

if [ "$mode" = "done" ]; then
  if [ "$step" -le 3 ]; then cp "lab/steps/step$step.py" sous_chef/agent.py; else cp lab/steps/final.py sous_chef/agent.py; fi
  git checkout -- server/main.py server/static/app.js
  echo "✅ Loaded the finished step $step code."
else
  git checkout -- server/main.py server/static/app.js
  case "$step" in
    1|2|3) cp "lab/blanks/step$step.py" sous_chef/agent.py
           files="sous_chef/agent.py" ;;
    4)     cp lab/steps/final.py sous_chef/agent.py
           cp lab/blanks/main_step4.py server/main.py
           cp lab/blanks/app_step4.js server/static/app.js
           files="server/main.py server/static/app.js" ;;
    5)     cp lab/steps/final.py sous_chef/agent.py
           cp lab/blanks/main_step5.py server/main.py
           files="server/main.py" ;;
  esac
  echo "✏️  Step $step loaded. Fill in the ✏️ lines in: $files"
  for f in $files; do echo "   Open it with: cloudshell edit $f"; done
  echo "   Stuck? ./lab/step.sh $step done"
fi
[ -f .env ] || ./lab/setup.sh
if [ "$step" -le 3 ]; then
  echo "Run: uv run adk web --port 8080 --allow_origins \"*\""
else
  echo "Run: uv run uvicorn server.main:app --port 8080"
fi
