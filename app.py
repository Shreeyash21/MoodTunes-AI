"""Root FastAPI entrypoint for automatic detectors.

Some deployment tools expect an `app` variable at repository root
(e.g. `app.py`). Re-export the application from `backend.main` so
those detectors find the FastAPI instance.
"""
from backend.main import app  # re-export FastAPI app
