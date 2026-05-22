from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - optional local convenience
    pass

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .emotion_engine import EmotionEngine, SUPPORTED_EMOTIONS
from .spotify_client import SpotifyRecommendationService, supported_profiles
from .storage import MoodMemory


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="MoodTunes AI",
    description="Real time emotion-aware music recommendations with webcam analysis and Spotify integration.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

emotion_engine = EmotionEngine()
mood_memory = MoodMemory()
spotify = SpotifyRecommendationService()


class AnalyzeFrameRequest(BaseModel):
    image: str = Field(..., min_length=32)
    sessionId: str = Field(default="default", min_length=1, max_length=80)
    width: int | None = Field(default=None, ge=1, le=4096)
    height: int | None = Field(default=None, ge=1, le=4096)


class FeedbackRequest(BaseModel):
    sessionId: str = Field(default="default", min_length=1, max_length=80)
    emotion: str
    action: str = Field(pattern="^(liked|skipped|saved)$")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "app": "MoodTunes AI",
        "emotionEngine": emotion_engine.status(),
        "spotify": spotify.status(),
        "profiles": supported_profiles(),
    }


@app.post("/api/analyze-frame")
def analyze_frame(payload: AnalyzeFrameRequest) -> dict[str, Any]:
    try:
        analysis = emotion_engine.analyze_frame(
            payload.image,
            width=payload.width,
            height=payload.height,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    mood_memory.record(payload.sessionId, analysis)
    analytics = mood_memory.analytics(payload.sessionId)
    recommendation = spotify.recommend(
        analysis["primaryEmotion"],
        confidence=analysis["confidence"],
        analytics=analytics,
    )

    return {
        "sessionId": payload.sessionId,
        "analysis": analysis,
        "recommendation": recommendation,
        "history": mood_memory.history(payload.sessionId),
        "analytics": analytics,
    }


@app.get("/api/history/{session_id}")
def session_history(session_id: str) -> dict[str, Any]:
    return {
        "sessionId": session_id,
        "history": mood_memory.history(session_id),
        "analytics": mood_memory.analytics(session_id),
    }


@app.get("/api/recommendations/{emotion}")
def recommendation_for_emotion(emotion: str, confidence: float = 0.5) -> dict[str, Any]:
    normalized = emotion.lower()
    if normalized not in SUPPORTED_EMOTIONS:
        raise HTTPException(status_code=404, detail=f"Unsupported emotion: {emotion}")
    return spotify.recommend(normalized, confidence=confidence)


@app.get("/api/spotify/status")
def spotify_status() -> dict[str, Any]:
    return spotify.status()


@app.post("/api/feedback")
def recommendation_feedback(payload: FeedbackRequest) -> dict[str, Any]:
    emotion = payload.emotion.lower()
    if emotion not in SUPPORTED_EMOTIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported emotion: {payload.emotion}")
    feedback = mood_memory.add_feedback(payload.sessionId, emotion, payload.action)
    return {"sessionId": payload.sessionId, "feedback": feedback}

