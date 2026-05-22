# MoodTunes AI

MoodTunes AI is a real time emotion-aware music player. It captures webcam frames in the browser, analyzes facial expression signals in a FastAPI backend, and adapts Spotify playlist recommendations to the detected mood.

## What is included

- Live webcam UI with face overlays, emotion labels, confidence scores, and model status.
- FastAPI backend for frame analysis, mood history, analytics, stress alerts, and Spotify recommendations.
- OpenCV face detection when installed.
- DeepFace emotion classification when optional ML dependencies are installed.
- A labeled heuristic fallback so the app remains runnable before heavy ML packages are configured.
- Spotify playlist playback through embedded Spotify players.
- Spotify Web API playlist search when `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` are configured.
- Session-based mood history, recommendation feedback, and adaptive query logic for stress or volatile mood patterns.

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000` and allow camera access.

## Optional DeepFace model

For trained deep learning emotion detection, install the optional ML dependencies:

```powershell
pip install -r requirements-ml.txt
```

DeepFace and TensorFlow have stricter Python compatibility than FastAPI. Python 3.10 to 3.12 is recommended for the ML path. Without DeepFace, MoodTunes AI still uses OpenCV face detection and a visual heuristic mode that is marked in the UI.

## Spotify setup

1. Create a Spotify app in the Spotify Developer Dashboard.
2. Add the Client ID and Client Secret to `.env`.
3. Restart the FastAPI server.

With credentials, the backend searches Spotify playlists for each detected emotion. Without credentials, it uses curated fallback playlist embeds.

## API

- `GET /api/health` returns model, Spotify, and profile status.
- `POST /api/analyze-frame` accepts `{ image, sessionId, width, height }` and returns emotion analysis, recommendations, history, and analytics.
- `GET /api/history/{session_id}` returns session mood history and dashboard metrics.
- `GET /api/recommendations/{emotion}` returns a Spotify recommendation for a supported emotion.
- `POST /api/feedback` records `liked`, `saved`, or `skipped` feedback for lightweight playlist learning.

Supported emotions are `happy`, `sad`, `angry`, `calm`, `stressed`, `surprised`, and `neutral`.

