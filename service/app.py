"""AI service (Capstone II, Sprint 5): small FastAPI server on Render.

The Express backend calls:
  POST /ai/trips   -> run the full pipeline and return a trip preview
  POST /ai/warmup  -> wake the server (Render free tier sleeps when idle)

Pipeline for /ai/trips:
  1. filter published places in the province, open on the trip dates
  2. reserve hotel budget -> remaining daily budget
  3. score attractions + dining with the saved model (uses ml/features.py)
  4. pick top places within budget, time limit and 10 stops/day
  5. group into days (k-means on coordinates)
  6. add hotel + lunch/dinner
  7. order each day with ml/route.py
  8. cost + warnings

Run locally (later):  uvicorn service.app:app --reload
"""
