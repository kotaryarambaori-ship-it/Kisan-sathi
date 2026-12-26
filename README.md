# किसान साथी (Kisan Saathi)

Hindi-first farmer website with login-first access, responsive frontend, FastAPI backend, SQLAlchemy database and crop image classification.

## Features in this initial build
- Email/password registration and login; password hashes use PBKDF2 and API sessions use signed JWTs.
- SQLite for local development; PostgreSQL supported using DATABASE_URL.
- Authenticated crop-leaf photo upload and AI image classification through Hugging Face Inference API.
- Per-user diagnosis history and deletion.
- Mobile-friendly colourful Hindi UI.

## AI model
Default model: https://huggingface.co/Armaan457/AgriVerse-Vision . Configure HF_TOKEN on the server and optionally HF_MODEL_ID. The Hugging Face account must have access to the model/inference provider. If unavailable, the API returns an error rather than making up a diagnosis. Model outputs are screening suggestions only, not confirmed disease identification or pesticide advice. Confirm with a qualified local agricultural expert.

## Run locally
Python 3.11+: install requirements with `pip install -r requirements.txt`, set APP_SECRET and HF_TOKEN, then run `uvicorn backend.main:app --reload`. Open http://127.0.0.1:8000.

## Deploy on Render
1. Create a Render Web Service from this repository and use the render.yaml blueprint.
2. Add HF_TOKEN as a secret environment variable.
3. Create a Render PostgreSQL database and set DATABASE_URL to its Internal Database URL.
4. Ensure APP_SECRET is a unique strong value; Render blueprint generates one.
5. Deploy and test /api/health, registration, login and photo diagnosis.

SQLite is for local testing. Use PostgreSQL for persistent production data on Render.

## API
GET /api/health; POST /api/register; POST /api/login; GET /api/me; POST /api/diagnose (multipart field `image`); GET /api/history; DELETE /api/history/{record_id}.

## Not yet connected
Live mandi prices, weather, official government scheme feeds, OTP/SMS and expert chat require separate trusted data providers/API credentials. Those are not falsely represented as live in this build.
