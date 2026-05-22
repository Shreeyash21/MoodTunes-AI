from __future__ import annotations

import base64
import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any

from .emotion_engine import SUPPORTED_EMOTIONS


EMOTION_PROFILES: dict[str, dict[str, Any]] = {
    "happy": {
        "label": "Bright lift",
        "query": "happy upbeat pop mood booster",
        "intent": "Keep the positive momentum moving with high valence tracks.",
        "energy": 0.84,
        "valence": 0.92,
        "tags": ["upbeat", "bright", "dance"],
        "fallback": {
            "name": "Happy Hits",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DXdPec7aLTmlC",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DXdPec7aLTmlC",
        },
    },
    "sad": {
        "label": "Gentle repair",
        "query": "sad acoustic comfort mellow playlist",
        "intent": "Meet the mood softly, then move toward warmer textures.",
        "energy": 0.28,
        "valence": 0.34,
        "tags": ["acoustic", "soft", "comfort"],
        "fallback": {
            "name": "Sad Songs",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DX7qK8ma5wgG1",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DX7qK8ma5wgG1",
        },
    },
    "angry": {
        "label": "Cooldown arc",
        "query": "angry release rock workout cooldown playlist",
        "intent": "Start with controlled intensity and guide the session down.",
        "energy": 0.72,
        "valence": 0.42,
        "tags": ["release", "rock", "cooldown"],
        "fallback": {
            "name": "Rock Hard",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DWWJOmJ7nRx0C",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DWWJOmJ7nRx0C",
        },
    },
    "calm": {
        "label": "Deep settle",
        "query": "calm ambient peaceful piano playlist",
        "intent": "Preserve calm with spacious, low distraction music.",
        "energy": 0.18,
        "valence": 0.66,
        "tags": ["ambient", "piano", "slow"],
        "fallback": {
            "name": "Peaceful Piano",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DX4sWSpwq3LiO",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DX4sWSpwq3LiO",
        },
    },
    "stressed": {
        "label": "Nervous system reset",
        "query": "stress relief breathing meditation calm playlist",
        "intent": "Lower energy and reduce rhythmic pressure.",
        "energy": 0.16,
        "valence": 0.58,
        "tags": ["breathing", "meditation", "relief"],
        "fallback": {
            "name": "Peaceful Meditation",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DWZqd5JICZI0u",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DWZqd5JICZI0u",
        },
    },
    "surprised": {
        "label": "Curious spark",
        "query": "fresh discovery upbeat indie electronic playlist",
        "intent": "Channel surprise into playful discovery.",
        "energy": 0.68,
        "valence": 0.74,
        "tags": ["discovery", "indie", "electronic"],
        "fallback": {
            "name": "Pop Rising",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DWUa8ZRTfalHk",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DWUa8ZRTfalHk",
        },
    },
    "neutral": {
        "label": "Focused flow",
        "query": "focus electronic deep work playlist",
        "intent": "Keep attention steady without forcing a mood shift.",
        "energy": 0.44,
        "valence": 0.55,
        "tags": ["focus", "steady", "instrumental"],
        "fallback": {
            "name": "Deep Focus",
            "artist": "Spotify",
            "spotifyUrl": "https://open.spotify.com/playlist/37i9dQZF1DWZeKCadgRdKQ",
            "embedUrl": "https://open.spotify.com/embed/playlist/37i9dQZF1DWZeKCadgRdKQ",
        },
    },
}


class SpotifyRecommendationService:
    """Spotify Web API search with curated playlist fallback."""

    def __init__(self) -> None:
        self.client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        self.client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "")
        self.market = os.getenv("SPOTIFY_MARKET", "US")
        self._token = ""
        self._token_expires_at = 0.0

    def status(self) -> dict[str, Any]:
        return {
            "enabled": bool(self.client_id and self.client_secret),
            "market": self.market,
            "mode": "spotify-api" if self.client_id and self.client_secret else "curated-fallback",
        }

    def recommend(
        self,
        emotion: str,
        *,
        confidence: float,
        analytics: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        profile = EMOTION_PROFILES.get(emotion, EMOTION_PROFILES["neutral"])
        query = self._adapt_query(profile, analytics or {})
        api_playlist = self._search_first_playlist(query)
        playlist = api_playlist or profile["fallback"]
        source = "spotify-api" if api_playlist else "curated-fallback"

        return {
            "emotion": emotion,
            "confidence": confidence,
            "label": profile["label"],
            "intent": profile["intent"],
            "energy": profile["energy"],
            "valence": profile["valence"],
            "tags": profile["tags"],
            "query": query,
            "source": source,
            "name": playlist["name"],
            "artist": playlist.get("artist", "Spotify"),
            "image": playlist.get("image", ""),
            "spotifyUrl": playlist["spotifyUrl"],
            "embedUrl": playlist["embedUrl"],
            "reason": self._reason(emotion, confidence, profile, analytics or {}),
        }

    def _adapt_query(self, profile: dict[str, Any], analytics: dict[str, Any]) -> str:
        query = profile["query"]
        stress_index = float(analytics.get("stressIndex", 0.0))
        volatility = float(analytics.get("volatility", 0.0))
        if stress_index > 0.42:
            query = "stress relief breathwork ambient calm"
        elif volatility > 0.58:
            query = f"{query} steady focus"
        return query

    def _reason(
        self,
        emotion: str,
        confidence: float,
        profile: dict[str, Any],
        analytics: dict[str, Any],
    ) -> str:
        if analytics.get("stressIndex", 0.0) > 0.42:
            return "Recent expressions show elevated intensity, so the recommendation shifts toward slower regulation audio."
        if confidence >= 0.5:
            return f"{emotion.title()} is the strongest signal, so the queue is tuned for {profile['label'].lower()}."
        return f"The signal is mixed, so the queue uses a balanced {profile['label'].lower()} profile."

    def _search_first_playlist(self, query: str) -> dict[str, str] | None:
        if not (self.client_id and self.client_secret):
            return None

        token = self._access_token()
        if not token:
            return None

        params = urllib.parse.urlencode(
            {
                "q": query,
                "type": "playlist",
                "limit": "1",
                "market": self.market,
            }
        )
        request = urllib.request.Request(
            f"https://api.spotify.com/v1/search?{params}",
            headers={"Authorization": f"Bearer {token}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            return None

        items = payload.get("playlists", {}).get("items", [])
        if not items:
            return None

        item = items[0]
        playlist_id = item.get("id")
        external_urls = item.get("external_urls", {})
        images = item.get("images") or []
        if not playlist_id:
            return None

        return {
            "name": item.get("name", "Spotify playlist"),
            "artist": item.get("owner", {}).get("display_name", "Spotify"),
            "spotifyUrl": external_urls.get("spotify", f"https://open.spotify.com/playlist/{playlist_id}"),
            "embedUrl": f"https://open.spotify.com/embed/playlist/{playlist_id}",
            "image": images[0]["url"] if images else "",
        }

    def _access_token(self) -> str:
        if self._token and time.time() < self._token_expires_at - 30:
            return self._token

        credentials = f"{self.client_id}:{self.client_secret}".encode("utf-8")
        encoded = base64.b64encode(credentials).decode("ascii")
        data = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("ascii")
        request = urllib.request.Request(
            "https://accounts.spotify.com/api/token",
            data=data,
            headers={
                "Authorization": f"Basic {encoded}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            return ""

        self._token = payload.get("access_token", "")
        self._token_expires_at = time.time() + float(payload.get("expires_in", 3000))
        return self._token


def supported_profiles() -> dict[str, dict[str, Any]]:
    return {
        emotion: {
            "label": profile["label"],
            "intent": profile["intent"],
            "energy": profile["energy"],
            "valence": profile["valence"],
            "tags": profile["tags"],
        }
        for emotion, profile in EMOTION_PROFILES.items()
        if emotion in SUPPORTED_EMOTIONS
    }

