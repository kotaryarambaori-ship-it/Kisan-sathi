import os, io, base64, hashlib, hmac, logging, threading, json, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, String, Integer, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from PIL import Image, UnidentifiedImageError
from transformers import pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('kisan-saathi')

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
MODEL_LOCK = threading.Lock()
INFERENCE_LOCK = threading.Lock()

def get_classifier():
    global CLASSIFIER
    if CLASSIFIER is None:
        with MODEL_LOCK:
            if CLASSIFIER is None:
                import torch
                torch.set_num_threads(1)
                model = os.getenv("HF_MODEL_ID", "Armaan457/AgriVerse-Vision")
                logger.info("Loading crop disease model: %s", model)
                CLASSIFIER = pipeline(
                    "image-classification",
                    model=model,
                    device=-1,
                    model_kwargs={"low_cpu_mem_usage": True}
                )
                logger.info("Crop disease model loaded successfully")
    return CLASSIFIER

def run_prediction(picture):
    # Keep only one inference running at a time on the small free instance.
    with INFERENCE_LOCK:
        classifier = get_classifier()
        return classifier(picture, top_k=5)

@app.post("/api/diagnose")
async def diagnose(image: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(db_session)):
    if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "कृपया JPG, PNG या WEBP पत्ती की फोटो अपलोड करें।")
    raw = await image.read()
    if len(raw) > 8 * 1024 * 1024: raise HTTPException(413, "फोटो 8 MB से छोटी रखें।")
    try:
        picture = Image.open(io.BytesIO(raw)).convert("RGB")
        if picture.width < 80 or picture.height < 80: raise ValueError("छोटी फोटो")
        # Limit oversized phone photos before sending them to the vision model.
        picture.thumbnail((1024, 1024))
    except (UnidentifiedImageError, ValueError):
        raise HTTPException(400, "फोटो पढ़ी नहीं जा सकी। साफ पत्ती की फोटो लें।")
    try:
        predictions = await run_in_threadpool(run_prediction, picture)
    except Exception as exc:
        logger.exception("Crop diagnosis failed")
        raise HTTPException(502, "AI जाँच पूरी नहीं हो सकी। सर्वर पर मॉडल डाउनलोड, RAM या मॉडल लोड की समस्या है। कुछ देर बाद दोबारा कोशिश करें।")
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



@app.get("/api/mandi")
async def mandi_prices(commodity: str, state: Optional[str] = None, district: Optional[str] = None, market: Optional[str] = None, date: Optional[str] = None, limit: int = 1000):
    """Agmarknet proxy: use real records only; when date is omitted, search the latest 30 days."""
    def clean(value):
        return (value or "").replace("\u200b", "").replace("\ufeff", "").strip()

    raw_commodity = clean(commodity)
    if not raw_commodity:
        raise HTTPException(400, "फसल का नाम लिखें।")
    if len(raw_commodity) > 100 or any(len(clean(v)) > 100 for v in (state, district, market)):
        raise HTTPException(400, "खोज का नाम बहुत लंबा है।")
    if date:
        try:
            selected_day = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(400, "तारीख YYYY-MM-DD प्रारूप में लिखें।")
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        if selected_day > today:
            raise HTTPException(400, "भविष्य की तारीख की मंडी रिपोर्ट उपलब्ध नहीं हो सकती।")
        if (today - selected_day).days > 29:
            raise HTTPException(400, "कृपया पिछले 30 दिनों के भीतर की तारीख चुनें।")

    commodity_aliases = {
        "धान": "Paddy(Common)", "dhan": "Paddy(Common)",
        "धान सामान्य": "Paddy(Common)", "धान (सामान्य)": "Paddy(Common)",
        "धान कॉमन": "Paddy(Common)", "paddy": "Paddy(Common)",
        "गेहूं": "Wheat", "गेहूँ": "Wheat", "गेंहू": "Wheat", "gehu": "Wheat", "gehun": "Wheat",
        "चावल": "Rice", "आलू": "Potato", "प्याज": "Onion", "टमाटर": "Tomato",
        "मक्का": "Maize", "मकई": "Maize", "चना": "Gram", "सरसों": "Mustard",
        "सोयाबीन": "Soyabean", "कपास": "Cotton", "लहसुन": "Garlic", "बाजरा": "Bajra",
        "ज्वार": "Jowar", "अरहर": "Tur/Arhar", "तुअर": "Tur/Arhar",
        "मूंगफली": "Groundnut", "मटर": "Peas", "मूंग": "Moong(Green Gram)",
        "उड़द": "Urad", "मसूर": "Lentil", "जौ": "Barley", "तिल": "Sesamum",
        "केला": "Banana", "सेब": "Apple", "अंगूर": "Grapes", "भिंडी": "Bhindi",
        "बैंगन": "Brinjal", "फूलगोभी": "Cauliflower", "पत्ता गोभी": "Cabbage"
    }
    commodity = commodity_aliases.get(raw_commodity.casefold(), raw_commodity)
    state_value = clean(state)
    district_value = clean(district)
    state_aliases = {"उत्तर प्रदेश": "Uttar Pradesh", "up": "Uttar Pradesh", "यूपी": "Uttar Pradesh"}
    state_value = state_aliases.get(state_value.casefold(), state_value)
    district_aliases = {
        "प्रयागराज": "Prayagraj", "इलाहाबाद": "Allahabad",
        "prayagraj": "Prayagraj", "allahabad": "Allahabad"
    }
    district_value = district_aliases.get(district_value.casefold(), district_value)

    base = {"commodity": commodity, "limit": max(1, min(limit, 1000))}
    if market and clean(market):
        base["market"] = clean(market)

    # If the user selects a district, return only that district's records.
    # If no district is selected, return all available records for the state.
    attempts = []
    if state_value and district_value:
        attempts.append((dict(base, state=state_value, district=district_value), "district"))
    elif state_value:
        attempts.append((dict(base, state=state_value), "state"))
    else:
        attempts.append((dict(base), "india"))

    headers = {"Accept": "application/json", "User-Agent": "Kisan-Saathi/1.1"}
    api_key = (os.getenv("MANDI_API_KEY") or os.getenv("INDIA_API_KEY") or os.getenv("API_KEY") or "").strip()
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
        headers["X-API-Key"] = api_key

    def fetch():
        last_payload = {"data": [], "meta": {}}
        india_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        # A selected date is exact. Without a date, collect the newest and
        # previous available report days so the UI can show both separately.
        dates = ([selected_day - timedelta(days=i) for i in range((selected_day - (india_now - timedelta(days=29))).days + 1)] if date else [india_now - timedelta(days=i) for i in range(30)])
        combined_rows = []
        found_days = []
        for report_day in dates:
            day_rows = []
            for params, scope in attempts:
                query = dict(params, date=report_day.isoformat())
                url = "https://api.dharun.dev/v1/mandi?" + urllib.parse.urlencode(query)
                request = urllib.request.Request(url, headers=headers)
                try:
                    with urllib.request.urlopen(request, timeout=18) as response:
                        payload = json.loads(response.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    detail = ""
                    try:
                        detail = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message", "")
                    except Exception:
                        pass
                    logger.error("Mandi provider HTTP %s commodity=%s date=%s detail=%s", exc.code, commodity, query.get("date"), detail)
                    if exc.code in (401, 403, 429, 503):
                        raise
                    continue
                rows = payload.get("data", []) if isinstance(payload, dict) else payload if isinstance(payload, list) else []
                logger.info("Mandi lookup commodity=%s date=%s scope=%s rows=%s", commodity, query.get("date"), scope, len(rows))
                last_payload = payload if isinstance(payload, dict) else {"data": rows, "meta": {}}
                if rows:
                    day_rows = rows
                    break
            if day_rows:
                found_days.append(report_day.isoformat())
                for row in day_rows:
                    item = dict(row)
                    if not any(item.get(k) not in (None, "") for k in ("arrival_date", "date", "report_date")):
                        item["report_date"] = report_day.isoformat()
                    combined_rows.append(item)
                if len(found_days) >= 2:
                    break
        if combined_rows:
            last_payload["data"] = combined_rows
            last_payload["search_scope"] = attempts[0][1]
            last_payload["report_date"] = found_days[0]
            last_payload["report_dates"] = found_days
            last_payload["search_note"] = (
                "केवल चुने गए जिले की उपलब्ध मंडियाँ दिखाई गई हैं।" if attempts[0][1] == "district" else
                "चुने गए राज्य के सभी जिलों की उपलब्ध मंडियाँ दिखाई गई हैं।" if attempts[0][1] == "state" else
                "पूरे भारत के सभी राज्यों और जिलों की उपलब्ध मंडियाँ दिखाई गई हैं।"
            )
        return last_payload

    try:
        result = await run_in_threadpool(fetch)
        if isinstance(result, dict) and result.get("error"):
            raise HTTPException(502, result["error"].get("message", "मंडी डेटा सेवा में समस्या है।"))
        return result
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(502, "मंडी API की कुंजी स्वीकार नहीं हुई। Render में MANDI_API_KEY जाँचें।")
        if exc.code == 429:
            raise HTTPException(503, "मंडी API की सीमा पूरी हो गई है। थोड़ी देर बाद फिर कोशिश करें।")
        if exc.code == 503:
            raise HTTPException(503, "मंडी डेटा स्रोत अभी उपलब्ध नहीं है।")
        raise HTTPException(502, "मंडी डेटा सेवा ने अनुरोध स्वीकार नहीं किया।")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        logger.exception("Mandi data provider unavailable")
        raise HTTPException(502, "अभी मंडी डेटा सेवा उपलब्ध नहीं है। थोड़ी देर बाद फिर कोशिश करें।")

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
