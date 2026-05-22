from __future__ import annotations

from collections import Counter, defaultdict, deque
from statistics import mean
from typing import Any

from .emotion_engine import SUPPORTED_EMOTIONS


class MoodMemory:
    """In-memory session history and lightweight preference learning."""

    def __init__(self, max_events: int = 160) -> None:
        self._events: dict[str, deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=max_events))
        self._feedback: dict[str, Counter[str]] = defaultdict(Counter)

    def record(self, session_id: str, analysis: dict[str, Any]) -> dict[str, Any]:
        event = {
            "timestamp": analysis["timestamp"],
            "emotion": analysis["primaryEmotion"],
            "confidence": analysis["confidence"],
            "faceCount": analysis.get("faceCount", 0),
            "modelMode": analysis.get("model", {}).get("mode", "unknown"),
        }
        self._events[session_id].append(event)
        return event

    def history(self, session_id: str, limit: int = 40) -> list[dict[str, Any]]:
        events = list(self._events[session_id])
        return events[-limit:]

    def analytics(self, session_id: str) -> dict[str, Any]:
        events = list(self._events[session_id])
        counts = Counter(event["emotion"] for event in events)
        total = max(len(events), 1)
        recent = events[-12:]
        stress_events = [event for event in recent if event["emotion"] in {"stressed", "angry"}]
        calm_events = [event for event in recent if event["emotion"] in {"calm", "neutral", "happy"}]
        confidence_values = [event["confidence"] for event in events] or [0.0]

        dominant = counts.most_common(1)[0][0] if counts else "neutral"
        transitions = sum(
            1
            for previous, current in zip(events, events[1:])
            if previous["emotion"] != current["emotion"]
        )
        volatility = transitions / max(len(events) - 1, 1)
        stress_index = len(stress_events) / max(len(recent), 1)
        calm_index = len(calm_events) / max(len(recent), 1)

        alerts = []
        if len(stress_events) >= 4 and stress_index >= 0.45:
            alerts.append(
                {
                    "type": "stress",
                    "message": "Stress pattern detected. Switching recommendations toward slower, lower energy audio.",
                }
            )
        if recent and recent[-1]["emotion"] == "angry" and recent[-1]["confidence"] >= 0.42:
            alerts.append(
                {
                    "type": "regulation",
                    "message": "High intensity expression detected. A cooldown playlist is ready.",
                }
            )

        return {
            "totalFrames": len(events),
            "counts": {emotion: counts.get(emotion, 0) for emotion in SUPPORTED_EMOTIONS},
            "dominantEmotion": dominant,
            "averageConfidence": round(mean(confidence_values), 4),
            "stressIndex": round(stress_index, 4),
            "calmIndex": round(calm_index, 4),
            "volatility": round(volatility, 4),
            "timeline": events[-30:],
            "alerts": alerts,
            "feedback": dict(self._feedback[session_id]),
        }

    def add_feedback(self, session_id: str, emotion: str, action: str) -> dict[str, Any]:
        key = f"{emotion}:{action}"
        self._feedback[session_id][key] += 1
        return dict(self._feedback[session_id])

