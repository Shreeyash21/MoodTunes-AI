import unittest

from backend.emotion_engine import SUPPORTED_EMOTIONS
from backend.spotify_client import EMOTION_PROFILES, SpotifyRecommendationService, supported_profiles
from backend.storage import MoodMemory


class RecommendationTests(unittest.TestCase):
    def test_every_supported_emotion_has_profile(self):
        for emotion in SUPPORTED_EMOTIONS:
            self.assertIn(emotion, EMOTION_PROFILES)
            recommendation = SpotifyRecommendationService().recommend(emotion, confidence=0.6)
            self.assertEqual(recommendation["emotion"], emotion)
            self.assertIn("embedUrl", recommendation)

    def test_supported_profiles_are_public_safe(self):
        profiles = supported_profiles()
        self.assertEqual(set(profiles), set(SUPPORTED_EMOTIONS))
        self.assertNotIn("fallback", profiles["happy"])

    def test_stress_analytics_raise_alert(self):
        memory = MoodMemory()
        for index in range(5):
            memory.record(
                "test",
                {
                    "timestamp": float(index),
                    "primaryEmotion": "stressed",
                    "confidence": 0.7,
                    "faceCount": 1,
                    "model": {"mode": "test"},
                },
            )
        analytics = memory.analytics("test")
        self.assertGreaterEqual(analytics["stressIndex"], 0.45)
        self.assertTrue(analytics["alerts"])


if __name__ == "__main__":
    unittest.main()
