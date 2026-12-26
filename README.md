# किसान साथी (Kisan Saathi)

Hindi-first farmer website with login-first access, responsive frontend, FastAPI backend, SQLAlchemy database and crop image classification.

## Features in this first GitHub build
- Email/password registration and login; passwords are PBKDF2 hashed and API sessions use signed JWTs.
- SQLite for local testing; PostgreSQL supported through DATABASE_URL.
- Authenticated crop-leaf photo upload and local Transformers/PyTorch AI inference.
- Private diagnosis history per account and report deletion.
- Responsive Hindi dashboard with multi-colour service cards.

## AI model
The default model is [Armaan457/AgriVerse-Vision](https://huggingface.co/Armaan457/AgriVerse-Vision), a public ViT image classifier whose model card lists 60 classes across 16 crop species. The backend downloads and runs the model locally with Transformers; no HF_TOKEN is required. Hugging Face currently marks this model as not deployed by an Inference Provider, so this project does not call the hosted serverless inference API. See the model card and its self-reported evaluation details before relying on it. The model is an initial screening aid only, not a confirmed diagnosis or pesticide prescription. Verify with a qualified local agricultural expert.

The model has about 85.8M parameters. First inference downloads model weights and can be slow; use a server with sufficient RAM (around 2 GB or more recommended) and disk/network capacity. A small/free web-service instance may run out of memory.

## Run locally
Python 3.11+: install dependencies using `pip install -r requirements.txt`, then run `uvicorn backend.main:app --reload`. Open http://127.0.0.1:8000. The first AI diagnosis downloads model weights from Hugging Face.

## Deploy on Render
1. Create a Web Service from this GitHub repository using the included render.yaml build and start commands.
2. Set APP_SECRET to a long random secret (the blueprint can generate one).
3. Create PostgreSQL and set DATABASE_URL to its Internal Database URL. SQLite on an ephemeral web-service filesystem is not production-persistent.
4. Choose a service size with at least about 2 GB RAM for local model inference; check current Render pricing before applying a paid plan.
5. Deploy and test /api/health, register, login and photo diagnosis.

## API
- GET /api/health
- POST /api/register
- POST /api/login
- GET /api/me (Bearer token)
- POST /api/diagnose (multipart field `image`, Bearer token)
- GET /api/history (Bearer token)
- DELETE /api/history/{record_id} (Bearer token)

## Not yet connected
Live mandi prices, live weather, official government scheme feeds, OTP/SMS, expert chat, and live market/product listings still need trusted data sources and provider credentials. The current dashboard labels these as upcoming rather than inventing live data. The AI output can be wrong; do not apply pesticide based only on this result.
