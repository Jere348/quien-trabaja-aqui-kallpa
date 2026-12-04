---
title: ¿Quién trabaja aquí?
emoji: 🧑‍🚒
colorFrom: yellow
colorTo: blue
sdk: gradio
sdk_version: 6.33.0
python_version: "3.12"
app_file: app.py
pinned: false
license: cc-by-nc-sa-4.0
short_description: Juego de pictogramas guiado por IA para la Asociación Kallpa
---

# ¿Quién trabaja aquí? — Kallpa-Play AI

Juego de mesa adaptado con pictogramas para la **Asociación Educativa Kallpa** (Inteligencia Artificial 1ASI0404, UPC 2026-20).
Un agente inteligente piensa en un oficio y da pistas con pictogramas ARASAAC y voz —por ejemplo `[QUIÉN] + [LLEVA] + [BATA]`— hasta que la persona toca el oficio correcto en un tablero de 4, 6 o 12 tarjetas.

- **Baseline (Hito 1):** elige la pista por ganancia de información (ID3).
- **Modelo principal (Hito 2):** Q-Learning que aprende qué pista dar según el oficio, los fallos de la partida y el nivel de apoyo que necesita el jugador.
- **Juego final (Hito 3):** selector de dificultad, código en `frontend` / `backend` / `ia_models`, pruebas automáticas, calibración con partidas reales y despliegue.

**Juega en línea, sin instalar nada:** https://jere.pythonanywhere.com

## Cómo probarlo

Se necesita **Python 3.10 o superior** (Gradio 6 no funciona con versiones anteriores).

### Para el educador: doble clic

Descarga el proyecto y abre **`iniciar_windows.bat`** (Windows) o **`iniciar_linux.sh`** (Linux y macOS). La primera vez instala lo necesario (requiere internet); después funciona sin conexión. El juego se abre en http://127.0.0.1:7860.

### Linux / macOS

```bash
git clone https://github.com/Jere348/quien-trabaja-aqui-kallpa.git
cd quien-trabaja-aqui-kallpa
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

### Windows (PowerShell)

```powershell
git clone https://github.com/Jere348/quien-trabaja-aqui-kallpa.git
cd quien-trabaja-aqui-kallpa
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Si PowerShell no deja activar el entorno, ejecuta antes `Set-ExecutionPolicy -Scope Process RemoteSigned`.
En el símbolo del sistema (cmd) el entorno se activa con `.venv\Scripts\activate.bat`.

Abre http://127.0.0.1:7860 y toca la pantalla una vez para que suene la voz.
El juego ya trae la tabla Q entrenada (`datos/q_tabla.json`) y las voces (`datos/audio/`), así que funciona sin internet.
`python app.py --compartir` crea además un enlace público temporal de Gradio para abrir el juego desde otro dispositivo.

## Despliegue web (Hugging Face Spaces)

El repositorio ya está listo para un Space de Gradio: `app.py` es el punto de entrada y la cabecera de este README tiene la configuración.

1. En https://huggingface.co/new-space crea un Space con SDK **Gradio** (por ejemplo `quien-trabaja-aqui`).
2. Sube el proyecto desde la carpeta del repositorio:

```bash
pip install huggingface_hub
hf auth login
hf upload <usuario>/quien-trabaja-aqui . . --repo-type space --exclude ".venv/*" --exclude ".git/*" --exclude "datos/registro/*"
```

El Space queda en `https://huggingface.co/spaces/<usuario>/quien-trabaja-aqui`.

### Otros servidores (PythonAnywhere, Render…)

`asgi.py` expone el juego como aplicación ASGI: `uvicorn asgi:app`. Solo hace falta instalar `gradio` y `gTTS`.

## Entrenar, evaluar y calibrar el agente

Con el entorno activado y dentro de `codigo/` (los comandos son iguales en Linux y Windows):

```bash
python -m ia_models.agente_id3          # Hito 1: partida en consola con el baseline ID3
python -m ia_models.agente_id3 --sim    # Hito 1: métricas del baseline con jugador ideal
python -m ia_models.q_learning          # entrena Q-Learning y guarda datos/q_tabla.json (~5 s)
python -m ia_models.q_learning --demo   # partidas guiadas paso a paso con jugador simulado
python -m ia_models.q_learning --jugar  # sesión en consola con la política aprendida
python -m ia_models.evaluacion          # métricas y figuras en docs/ (~4 min)
python -m ia_models.calibrar            # estima la comprensión de cada pista con el registro de partidas
python -m ia_models.calibrar --escribir # además propone datos/modelo_jugador_calibrado.json
python -m backend.descargar_pictogramas # vuelve a bajar pictogramas faltantes de ARASAAC
```

En Windows, si la consola no muestra bien los emojis o las tildes, ejecuta antes `chcp 65001`.

## Pruebas

```bash
pip install pytest
python -m pytest -q tests
```

## Estructura

- `app.py` — punto de entrada (local y web)
- `iniciar_windows.bat`, `iniciar_linux.sh` — inicio con doble clic
- `codigo/`
  - `rutas.py` — rutas compartidas del proyecto
  - `frontend/juego.py` — tablero Gradio: pictogramas, voz y selector de tarjetas
  - `backend/`
    - `partida.py` — sesión, turnos, tablero y registro anónimo
    - `voz.py` — síntesis de voz con gTTS y caché de MP3
    - `descargar_pictogramas.py` — descarga del catálogo ARASAAC
  - `ia_models/`
    - `agente_id3.py` — reglas del juego y baseline ID3
    - `entorno.py` — el juego como MDP y jugador simulado
    - `q_learning.py` — entrenamiento y política del agente
    - `evaluacion.py` — comparación con el baseline, convergencia, dificultad y figuras
    - `calibrar.py` — calibración del jugador simulado con partidas reales
- `datos/`
  - `escenarios.json` — 12 oficios y sus atributos
  - `modelo_jugador.json` — supuestos del jugador simulado y de la recompensa
  - `q_tabla.json` — tabla Q entrenada
  - `pictogramas/`, `audio/` — catálogo ARASAAC y voces
  - `registro/partidas.csv` — se crea al jugar; registro anónimo de cada turno (no se sube al repositorio)
- `docs/` — informe final, manual de usuario, informe del Hito 2, resultados y figuras
- `tests/` — pruebas automáticas (pytest)

## Ramas

- `main` — solo versiones entregadas
- `develop` — integración; aquí se juntan los avances
- `hito-1`, `hito-2`, `hito-3` — trabajo de cada hito; se une a `develop` con Pull Request

## Créditos

Pictogramas: Sergio Palao. Procedencia: [ARASAAC](https://arasaac.org). Licencia: CC BY-NC-SA. Propiedad: Gobierno de Aragón (España).
