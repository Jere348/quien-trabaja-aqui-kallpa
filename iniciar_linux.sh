#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
if [ ! -f .venv/.instalado ]; then
  echo "Primera vez: instalando el juego (necesita internet)..."
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt && touch .venv/.instalado || {
    echo "No se pudo instalar. Revisa que tengas Python 3.10 o superior e internet."
    exit 1
  }
fi
.venv/bin/python app.py --abrir
