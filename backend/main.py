import os, io, base64, hashlib, hmac
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, String, Integer, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from PIL import Image, UnidentifiedImageError
import httpx
from transformers import pipeline

APP_SECRET = os.getenv("APP_SECRET", "change-this-secret-before-deploying")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./kisan_sathi.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

class Diagnosis(Base):
    __tablename__ = "diagnoses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str] = mapped_column(String(255))
    confidence: Mapped[float] = mapped_column(Float)
    advice: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

Base.metadata.create_all(engine)
app = FastAPI(title="Kisan Saathi API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

def db_session():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 210000)
    return base64.b64encode(salt + digest).decode()

def verify_password(password: str, saved: str) -> bool:
    try:
        raw = base64.b64decode(saved)
        expected = hashlib.pbkdf2_hmac("sha256", password.encode(), raw[:16], 210000)
        return hmac.compare_digest(expected, raw[16:])
    except Exception: return False

def make_token(user: User) -> str:
    return jwt.encode({"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(days=7)}, APP_SECRET, algorithm="HS256")

def current_user(authorization: Optional[str] = Header(default=None), db: Session = Depends(db_session)) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "कृपया पहले लॉगिन करें।")
    try:
        payload = jwt.decode(authorization[7:], APP_SECRET, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
    except Exception:
        raise HTTPException(401, "लॉगिन समाप्त हो गया है। दोबारा लॉगिन करें।")
    if not user: raise HTTPException(401, "खाता नहीं मिला।")
    return user

class RegisterBody(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginBody(BaseModel):
    email: EmailStr
    password: str

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Kisan Saathi API", "ai_model": os.getenv("HF_MODEL_ID", "Armaan457/AgriVerse-Vision"), "ai_ready": CLASSIFIER is not None, "ai_mode": "local_transformers", "model_loaded": CLASSIFIER is not None}

@app.post("/api/register")
def register(body: RegisterBody, db: Session = Depends(db_session)):
    if len(body.name.strip()) < 2 or len(body.password) < 8:
        raise HTTPException(400, "नाम लिखें और कम से कम 8 अक्षर का पासवर्ड रखें।")
    email = body.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "इस ईमेल से खाता पहले से मौजूद है।")
    user = User(name=body.name.strip(), email=email, password_hash=hash_password(body.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"token": make_token(user), "user": {"id": user.id, "name": user.name, "email": user.email}}

@app.post("/api/login")
def login(body: LoginBody, db: Session = Depends(db_session)):
    user = db.query(User).filter(User.email == body.email.lower().strip()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "ईमेल या पासवर्ड सही नहीं है।")
    return {"token": make_token(user), "user": {"id": user.id, "name": user.name, "email": user.email}}

@app.get("/api/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "email": user.email}

CLASSIFIER = None

def get_classifier():
    global CLASSIFIER
    if CLASSIFIER is None:
        model = os.getenv("HF_MODEL_ID", "Armaan457/AgriVerse-Vision")
        CLASSIFIER = pipeline("image-classification", model=model, device=-1)
    return CLASSIFIER

@app.post("/api/diagnose")
async def diagnose(image: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(db_session)):
    if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "कृपया JPG, PNG या WEBP पत्ती की फोटो अपलोड करें।")
    raw = await image.read()
    if len(raw) > 8 * 1024 * 1024: raise HTTPException(413, "फोटो 8 MB से छोटी रखें।")
    try:
        picture = Image.open(io.BytesIO(raw)).convert("RGB")
        if picture.width < 80 or picture.height < 80: raise ValueError("छोटी फोटो")
    except (UnidentifiedImageError, ValueError):
        raise HTTPException(400, "फोटो पढ़ी नहीं जा सकी। साफ पत्ती की फोटो लें।")
    try:
        predictions = get_classifier()(picture, top_k=5)
    except Exception:
        raise HTTPException(502, "AI मॉडल से जवाब नहीं मिला। सर्वर की मेमोरी और मॉडल डाउनलोड की उपलब्धता जाँचें।")
    if not predictions: raise HTTPException(502, "AI मॉडल ने कोई नतीजा नहीं दिया।")
    best = predictions[0]
    label = str(best["label"]).replace("___", " — ").replace("_", " ")
    confidence = float(best["score"])
    second_score = float(predictions[1]["score"]) if len(predictions) > 1 else 0.0
    uncertain = confidence < 0.80 or (confidence - second_score) < 0.15
    if uncertain:
        advice = "फोटो से बीमारी की भरोसेमंद पहचान नहीं हो पाई। कृपया पत्ती के आगे-पीछे की साफ, रोशनी वाली फोटो लें। अभी दवा न डालें; जरूरत हो तो कृषि विशेषज्ञ से जाँच कराएँ।"
        status = "uncertain"
        display_label = "पक्की पहचान नहीं हो पाई"
    elif "healthy" in label.lower():
        advice = "AI मॉडल को पत्ती स्वस्थ होने का संकेत मिला है, लेकिन इससे पूरे पौधे के स्वस्थ होने की पुष्टि नहीं होती। खेत की अन्य पत्तियाँ भी देखें।"
        status = "healthy"
        display_label = label
    else:
        advice = "AI को इस बीमारी का संकेत मिला है, यह अंतिम निदान नहीं है। दवा या छिड़काव करने से पहले कृषि विज्ञान केंद्र/कृषि अधिकारी से पुष्टि करें।"
        status = "review"
        display_label = label
    record = Diagnosis(user_id=user.id, label=display_label, confidence=confidence, advice=advice)
    db.add(record); db.commit(); db.refresh(record)
    return {"id": record.id, "label": display_label, "model_score": round(confidence * 100, 1), "confidence": round(confidence * 100, 1), "status": status, "advice": advice, "top_predictions": [{"label": p["label"], "confidence": round(float(p["score"]) * 100, 1)} for p in predictions[:5]], "note": "AI स्कोर सही होने की गारंटी नहीं है। मॉडल से बाहर की फसल/बीमारी में गलत पहचान संभव है। उपचार से पहले विशेषज्ञ से पुष्टि करें।"}

@app.get("/api/history")
def history(user: User = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.query(Diagnosis).filter(Diagnosis.user_id == user.id).order_by(Diagnosis.created_at.desc()).limit(30).all()
    return [{"id": r.id, "label": r.label, "confidence": round(r.confidence * 100, 1), "advice": r.advice, "created_at": r.created_at.isoformat()} for r in rows]

@app.delete("/api/history/{record_id}")
def delete_history(record_id: int, user: User = Depends(current_user), db: Session = Depends(db_session)):
    row = db.query(Diagnosis).filter(Diagnosis.id == record_id, Diagnosis.user_id == user.id).first()
    if not row: raise HTTPException(404, "रिकॉर्ड नहीं मिला।")
    db.delete(row); db.commit()
    return {"ok": True}


AGMARKNET_RESOURCE = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

@app.get("/api/mandi")
async def mandi_prices(commodity: str, state: Optional[str] = None, district: Optional[str] = None):
    """Search official daily wholesale mandi prices. API key stays on the server."""
    commodity = commodity.strip()
    if len(commodity) < 2 or len(commodity) > 80:
        raise HTTPException(400, "फसल/वस्तु का नाम कम से कम 2 अक्षर और अधिकतम 80 अक्षर लिखें।")
    api_key = os.getenv("DATA_GOV_IN_API_KEY", "").strip()
    if not api_key:
        return {"count": 0, "records": [], "source": "AGMARKNET / भारत सरकार", "source_url": "https://agmarknet.gov.in/", "dataset_url": "https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi", "unit": "INR per quintal", "message": "बिना API key के इस वेबसाइट में सरकारी रिकॉर्ड सीधे खोजना उपलब्ध नहीं है। सही भाव के लिए आधिकारिक AGMARKNET पोर्टल खोलें; यहाँ कोई अनुमानित भाव नहीं दिखाया जाएगा।"}
    params = {"api-key": api_key, "format": "json", "limit": "100", "offset": "0", "filters[commodity]": commodity}
    if state and state.strip(): params["filters[state]"] = state.strip()
    if district and district.strip(): params["filters[district]"] = district.strip()
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(AGMARKNET_RESOURCE, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "सरकारी मंडी डेटा से जवाब आने में देर हो रही है। थोड़ी देर बाद फिर कोशिश करें।")
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "सरकारी मंडी डेटा अभी उपलब्ध नहीं है। बाद में फिर कोशिश करें।")
    records = payload.get("records", []) if isinstance(payload, dict) else []
    wanted = commodity.casefold()
    rows = []
    for row in records:
        name = str(row.get("commodity", "")).strip()
        if wanted not in name.casefold() and name.casefold() not in wanted:
            continue
        rows.append({key: str(row.get(key, "") or "") for key in ("state", "district", "market", "commodity", "variety", "min_price", "max_price", "modal_price", "arrival_date")})
    return {"count": len(rows), "data_date": max((r["arrival_date"] for r in rows), default=""), "records": rows, "source": "AGMARKNET / data.gov.in", "unit": "INR per quintal"}

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
