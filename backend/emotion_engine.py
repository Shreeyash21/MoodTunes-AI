from __future__ import annotations

import base64
import hashlib
import time
from dataclasses import dataclass
from typing import Any

try:
    import cv2
    import numpy as np
except Exception:  # pragma: no cover - depends on optional native packages
    cv2 = None
    np = None

try:
    from deepface import DeepFace
except Exception:  # pragma: no cover - depends on optional ML packages
    DeepFace = None


SUPPORTED_EMOTIONS = [
    "happy",
    "sad",
    "angry",
    "calm",
    "stressed",
    "surprised",
    "neutral",
]


@dataclass(frozen=True)
class FaceBox:
    x: int
    y: int
    width: int
    height: int

    def as_dict(self) -> dict[str, int]:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
        }


class EmotionEngine:
    """Analyze webcam frames with optional DeepFace and OpenCV support."""

    def __init__(self) -> None:
        self.cv_available = cv2 is not None and np is not None
        self.deepface_available = DeepFace is not None and self.cv_available
        self.face_cascade = None

        if self.cv_available:
            cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            cascade = cv2.CascadeClassifier(cascade_path)
            if not cascade.empty():
                self.face_cascade = cascade

    def status(self) -> dict[str, Any]:
        if self.deepface_available:
            mode = "deepface"
        elif self.cv_available:
            mode = "opencv-heuristic"
        else:
            mode = "signal-demo"

        return {
            "mode": mode,
            "opencv": self.cv_available,
            "deepface": self.deepface_available,
            "faceDetector": self.face_cascade is not None,
            "emotions": SUPPORTED_EMOTIONS,
        }

    def analyze_frame(
        self,
        image_data: str,
        *,
        width: int | None = None,
        height: int | None = None,
    ) -> dict[str, Any]:
        raw = self._decode_image_payload(image_data)
        timestamp = time.time()

        if not self.cv_available:
            return self._demo_analysis(raw, width, height, timestamp)

        image = self._read_cv_image(raw)
        if image is None:
            raise ValueError("Frame could not be decoded as an image.")

        frame_height, frame_width = image.shape[:2]
        faces = self._detect_faces(image)
        if not faces:
            faces = [self._fallback_face(frame_width, frame_height)]

        analyzed_faces: list[dict[str, Any]] = []
        for index, face in enumerate(faces[:4]):
            x, y, w, h = face.x, face.y, face.width, face.height
            region = image[y : y + h, x : x + w]
            if region.size == 0:
                continue

            scores, model_mode = self._score_region(region, raw, index)
            dominant = max(scores, key=scores.get)
            analyzed_faces.append(
                {
                    "id": f"face-{index + 1}",
                    "box": face.as_dict(),
                    "emotion": dominant,
                    "confidence": round(scores[dominant], 4),
                    "scores": scores,
                    "model": model_mode,
                }
            )

        if not analyzed_faces:
            analyzed_faces = [self._demo_face(raw, width or frame_width, height or frame_height, timestamp)]

        aggregate_scores = self._average_scores([face["scores"] for face in analyzed_faces])
        primary_emotion = max(aggregate_scores, key=aggregate_scores.get)

        return {
            "timestamp": timestamp,
            "primaryEmotion": primary_emotion,
            "confidence": round(aggregate_scores[primary_emotion], 4),
            "scores": aggregate_scores,
            "faces": analyzed_faces,
            "faceCount": len(analyzed_faces),
            "frame": {"width": frame_width, "height": frame_height},
            "model": self.status(),
        }

    def _decode_image_payload(self, image_data: str) -> bytes:
        if "," in image_data and image_data.lower().startswith("data:"):
            image_data = image_data.split(",", 1)[1]
        try:
            return base64.b64decode(image_data, validate=False)
        except Exception as exc:
            raise ValueError("Frame payload is not valid base64 image data.") from exc

    def _read_cv_image(self, raw: bytes) -> Any:
        encoded = np.frombuffer(raw, dtype=np.uint8)
        return cv2.imdecode(encoded, cv2.IMREAD_COLOR)

    def _detect_faces(self, image: Any) -> list[FaceBox]:
        if self.face_cascade is None:
            return []

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        detected = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(48, 48),
        )
        faces = [FaceBox(int(x), int(y), int(w), int(h)) for (x, y, w, h) in detected]
        faces.sort(key=lambda box: box.width * box.height, reverse=True)
        return faces

    def _fallback_face(self, frame_width: int, frame_height: int) -> FaceBox:
        size = int(min(frame_width, frame_height) * 0.56)
        size = max(size, 96)
        x = max((frame_width - size) // 2, 0)
        y = max((frame_height - size) // 2, 0)
        return FaceBox(x, y, min(size, frame_width), min(size, frame_height))

    def _score_region(self, region: Any, raw: bytes, index: int) -> tuple[dict[str, float], str]:
        if self.deepface_available:
            try:
                result = DeepFace.analyze(
                    img_path=region,
                    actions=["emotion"],
                    detector_backend="skip",
                    enforce_detection=False,
                    silent=True,
                )
                if isinstance(result, list):
                    result = result[0]
                scores = self._map_deepface_scores(result.get("emotion", {}))
                return scores, "deepface"
            except Exception:
                pass

        return self._heuristic_scores(region, raw, index), "opencv-heuristic"

    def _map_deepface_scores(self, raw_scores: dict[str, float]) -> dict[str, float]:
        mapped = {
            "happy": float(raw_scores.get("happy", 0.0)),
            "sad": float(raw_scores.get("sad", 0.0)),
            "angry": float(raw_scores.get("angry", 0.0)) + float(raw_scores.get("disgust", 0.0)) * 0.5,
            "calm": float(raw_scores.get("neutral", 0.0)) * 0.45,
            "stressed": float(raw_scores.get("fear", 0.0)) + float(raw_scores.get("disgust", 0.0)) * 0.5,
            "surprised": float(raw_scores.get("surprise", 0.0)),
            "neutral": float(raw_scores.get("neutral", 0.0)) * 0.55,
        }
        return self._normalize_scores(mapped)

    def _heuristic_scores(self, region: Any, raw: bytes, index: int) -> dict[str, float]:
        hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)

        brightness = float(hsv[:, :, 2].mean() / 255.0)
        saturation = float(hsv[:, :, 1].mean() / 255.0)
        contrast = min(float(gray.std() / 96.0), 1.0)
        edge_density = min(float(cv2.Laplacian(gray, cv2.CV_64F).var() / 900.0), 1.0)
        jitter = self._stable_jitter(raw, index)

        scores = {
            "happy": 0.18 + brightness * 0.34 + saturation * 0.33 + jitter * 0.05,
            "sad": 0.2 + (1.0 - brightness) * 0.42 + (1.0 - saturation) * 0.12,
            "angry": 0.13 + contrast * 0.28 + edge_density * 0.2 + (1.0 - brightness) * 0.08,
            "calm": 0.24 + (1.0 - contrast) * 0.22 + (1.0 - edge_density) * 0.22 + brightness * 0.08,
            "stressed": 0.14 + edge_density * 0.35 + contrast * 0.25 + (1.0 - brightness) * 0.1,
            "surprised": 0.12 + brightness * 0.16 + edge_density * 0.24 + jitter * 0.14,
            "neutral": 0.26 + (1.0 - abs(brightness - 0.52)) * 0.16 + (1.0 - abs(saturation - 0.36)) * 0.12,
        }
        return self._normalize_scores(scores)

    def _demo_analysis(
        self,
        raw: bytes,
        width: int | None,
        height: int | None,
        timestamp: float,
    ) -> dict[str, Any]:
        frame_width = width or 640
        frame_height = height or 480
        face = self._demo_face(raw, frame_width, frame_height, timestamp)
        return {
            "timestamp": timestamp,
            "primaryEmotion": face["emotion"],
            "confidence": face["confidence"],
            "scores": face["scores"],
            "faces": [face],
            "faceCount": 1,
            "frame": {"width": frame_width, "height": frame_height},
            "model": self.status(),
        }

    def _demo_face(
        self,
        raw: bytes,
        width: int,
        height: int,
        timestamp: float,
    ) -> dict[str, Any]:
        digest = hashlib.sha256(raw[:4096] + str(int(timestamp // 4)).encode()).digest()
        weights = {emotion: 0.08 + digest[i] / 255 for i, emotion in enumerate(SUPPORTED_EMOTIONS)}
        scores = self._normalize_scores(weights)
        emotion = max(scores, key=scores.get)
        box = self._fallback_face(width, height)
        return {
            "id": "face-1",
            "box": box.as_dict(),
            "emotion": emotion,
            "confidence": round(scores[emotion], 4),
            "scores": scores,
            "model": "signal-demo",
        }

    def _average_scores(self, score_sets: list[dict[str, float]]) -> dict[str, float]:
        totals = {emotion: 0.0 for emotion in SUPPORTED_EMOTIONS}
        for scores in score_sets:
            for emotion in SUPPORTED_EMOTIONS:
                totals[emotion] += float(scores.get(emotion, 0.0))
        count = max(len(score_sets), 1)
        return {emotion: round(totals[emotion] / count, 4) for emotion in SUPPORTED_EMOTIONS}

    def _normalize_scores(self, scores: dict[str, float]) -> dict[str, float]:
        safe_scores = {emotion: max(float(scores.get(emotion, 0.0)), 0.001) for emotion in SUPPORTED_EMOTIONS}
        total = sum(safe_scores.values()) or 1.0
        return {emotion: round(value / total, 4) for emotion, value in safe_scores.items()}

    def _stable_jitter(self, raw: bytes, index: int) -> float:
        seed = hashlib.sha1(raw[index : index + 2048]).digest()[0]
        return seed / 255.0

