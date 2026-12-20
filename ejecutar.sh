#!/usr/bin/env bash
set -e
python -m pip install -q -r requirements.txt
python -m unittest -v test_motor
if [[ -z "${GROQ_API_KEY:-}" ]] && ! grep -qE '^GROQ_API_KEY=.+$' .env 2>/dev/null; then
  read -rs -p "Clave de API de Groq (oculta, Enter para continuar): " GROQ_API_KEY
  echo
  export GROQ_API_KEY
fi
python src/motor.py
python informe.py
