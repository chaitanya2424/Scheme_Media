import os
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Tuple
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta
import asyncio
from contextlib import asynccontextmanager

# ========== CONFIGURATION ==========
DATABASE_URL = os.getenv("DATABASE_URL", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
CACHE_TTL_MINUTES = int(os.getenv("CACHE_TTL_MINUTES", "10"))

import google.generativeai as genai
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# ========== GLOBALS ==========
recommendation_cache: Dict[str, Tuple[List[dict], datetime]] = {}
db_pool = None
embed_model = None

# ========== CACHE UTILS ==========
def get_cached_recommendations(user_id: str, limit: int, offset: int):
    cache_key = f"{user_id}:{limit}:{offset}"
    if cache_key in recommendation_cache:
        result, timestamp = recommendation_cache[cache_key]
        if datetime.now() - timestamp < timedelta(minutes=CACHE_TTL_MINUTES):
            return result
        else:
            del recommendation_cache[cache_key]
    return None

def set_cached_recommendations(user_id: str, limit: int, offset: int, result):
    cache_key = f"{user_id}:{limit}:{offset}"
    recommendation_cache[cache_key] = (result, datetime.now())

def invalidate_user_cache(user_id: str):
    keys_to_delete = [k for k in recommendation_cache.keys() if k.startswith(f"{user_id}:")]
    for k in keys_to_delete:
        del recommendation_cache[k]

async def cache_cleanup_task():
    while True:
        await asyncio.sleep(600)
        now = datetime.now()
        expired_keys = [
            k for k, v in recommendation_cache.items()
            if now - v[1] > timedelta(minutes=CACHE_TTL_MINUTES)
        ]
        for k in expired_keys:
            del recommendation_cache[k]

# ========== SERVER LIFECYCLE ==========
@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_pool, embed_model
    
    print("⏳ [1/3] Waking up database & building pool...")
    if DATABASE_URL:
        try:
            db_pool = await asyncio.to_thread(
                psycopg2.pool.SimpleConnectionPool, 1, 20, DATABASE_URL, cursor_factory=RealDictCursor
            )
            print("✅ Database connection pool created.")
        except Exception as e:
            print(f"❌ DB pool error: {e}")
    else:
        print("⚠️ DATABASE_URL is not set. The API will run until a database connection is configured.")
    
    print("⏳ [2/3] Loading AI embedding model (Downloading if first run)...")
    try:
        from sentence_transformers import SentenceTransformer
        embed_model = await asyncio.to_thread(SentenceTransformer, EMBEDDING_MODEL_NAME)
        print("✅ Embedding model loaded.")
    except Exception as e:
        print(f"❌ Failed to load SentenceTransformer: {e}")

    print("⏳ [3/3] Starting background cache cleaner...")
    cleanup_task = asyncio.create_task(cache_cleanup_task())
    print("🚀 SERVER FULLY BOOTED AND READY!")
    
    yield  
    
    cleanup_task.cancel()
    if db_pool:
        db_pool.closeall()
        print("🛑 Database pool closed.")

app = FastAPI(title="SchemeSocial API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    if not db_pool:
        raise HTTPException(status_code=500, detail="Database pool not initialized")
    conn = db_pool.getconn()
    try:
        yield conn
    finally:
        db_pool.putconn(conn)


# ========== PYDANTIC MODELS ==========
class LikeRequest(BaseModel): user_id: str; scheme_id: str
class RatingRequest(BaseModel): user_id: str; scheme_id: str; rating: int
class CommentRequest(BaseModel): user_id: str; scheme_id: str; content: str; parent_comment_id: Optional[str] = None
class TweetRequest(BaseModel): user_id: str; scheme_id: Optional[str] = None; content: str
class ReportRequest(BaseModel): user_id: str; scheme_id: str; reason: Optional[str] = "No reason given"
class ChatRequest(BaseModel): user_id: str; message: str
class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None; birth_date: Optional[str] = None; is_govt_employee: Optional[bool] = None
    is_pregnant_or_lactating: Optional[bool] = None; is_farmer: Optional[bool] = None; owns_cultivable_land: Optional[bool] = None
    is_taxpayer: Optional[bool] = None; is_pensioner_above_10k: Optional[bool] = None; no_pucca_house: Optional[bool] = None
    rural_required: Optional[bool] = None; annual_income: Optional[float] = None; is_sc_st: Optional[bool] = None
    has_bpl_card: Optional[bool] = None; has_eshram_card: Optional[bool] = None; is_mgnrega_worker: Optional[bool] = None
    is_divyang: Optional[bool] = None; has_yellow_ration_card: Optional[bool] = None; has_orange_ration_card: Optional[bool] = None
    has_business_plan: Optional[bool] = None; is_ews: Optional[bool] = None; is_lig: Optional[bool] = None
    is_mig: Optional[bool] = None; is_woman: Optional[bool] = None; is_unorganized_worker: Optional[bool] = None


# ========== ENDPOINTS ==========
@app.get("/")
def root():
    return {"message": "SchemeSocial API is running!"}

@app.get("/recommendations/{user_id}")
def get_recommendations(user_id: str, limit: int = 20, offset: int = 0, db=Depends(get_db)):
    cached = get_cached_recommendations(user_id, limit, offset)
    if cached is not None:
        return cached

    cur = db.cursor()
    query = """
        SELECT
            s.scheme_id, s.name, s.description_short, s.category, s.scheme_type, s.jurisdiction,
            COUNT(CASE WHEN usi.interaction_type = 'like' THEN 1 END) AS like_count,
            COALESCE(AVG(CASE WHEN usi.interaction_type = 'rating' THEN usi.rating_value END), 0.0) AS avg_rating
        FROM schemes s
        LEFT JOIN user_scheme_interactions usi ON s.scheme_id = usi.scheme_id
        WHERE user_matches_scheme(%s, s.scheme_id) = true
        GROUP BY s.scheme_id
        ORDER BY like_count DESC
        LIMIT %s OFFSET %s
    """
    cur.execute(query, (user_id, limit, offset))
    schemes = cur.fetchall()
    for s in schemes:
        s['avg_rating'] = round(float(s['avg_rating']), 1)
    set_cached_recommendations(user_id, limit, offset, schemes)
    return schemes

@app.get("/scheme/{scheme_id}")
def get_scheme_details(scheme_id: str, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM schemes WHERE scheme_id = %s", (scheme_id,))
    scheme = cur.fetchone()
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found")
    cur.execute("SELECT tag FROM scheme_search_tags WHERE scheme_id = %s", (scheme_id,))
    scheme['tags'] = [row['tag'] for row in cur.fetchall()]
    return scheme

@app.get("/scheme/{scheme_id}/similar")
def get_similar_schemes(scheme_id: str, limit: int = 4, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT scheme_id, name, description_short, category
        FROM schemes
        WHERE scheme_id != %s AND embedding IS NOT NULL
        ORDER BY embedding <=> (SELECT embedding FROM schemes WHERE scheme_id = %s)
        LIMIT %s
    """, (scheme_id, scheme_id, limit))
    return cur.fetchall()


# ========== AI HYBRID SEARCH ==========
@app.get("/schemes/search")
def search_schemes(q: str = "", tag: str = "", limit: int = 20, offset: int = 0, db=Depends(get_db)):
    print(f"\n🌟 NEW HYBRID SEARCH TRIGGERED FOR: '{q}'")
    
    cur = db.cursor()
    
    select_clause = """
        SELECT s.scheme_id, s.name, s.description_short, s.category, s.scheme_type,
               (SELECT COUNT(*) FROM user_scheme_interactions WHERE scheme_id = s.scheme_id AND interaction_type = 'like') AS like_count,
               (SELECT COALESCE(AVG(rating_value), 0.0) FROM user_scheme_interactions WHERE scheme_id = s.scheme_id AND interaction_type = 'rating') AS avg_rating
        FROM schemes s
    """
    params = []
    
    if q:
        if not embed_model:
            raise HTTPException(status_code=503, detail="AI Model loading. Try again in 5 seconds.")
            
        # 1. AI Vector Meaning
        query_vector = embed_model.encode(q).tolist()
        
        # 2. Split Keywords
        keywords = q.strip().split()
        keyword_conditions = []
        keyword_params = []
        for word in keywords:
            keyword_conditions.append("(s.name ILIKE %s OR s.description_short ILIKE %s)")
            keyword_params.extend([f"%{word}%", f"%{word}%"])
            
        keyword_sql = " OR ".join(keyword_conditions) if keyword_conditions else "1=0"
        
        query = select_clause + " WHERE s.embedding IS NOT NULL"
        
        if tag:
            query += " AND EXISTS (SELECT 1 FROM scheme_search_tags st WHERE st.scheme_id = s.scheme_id AND st.tag ILIKE %s)"
            params.append(f"%{tag}%")
            
        # 3. Hybrid Sorting Math
        query += f"""
            ORDER BY 
            (s.embedding <=> %s::vector) - (CASE WHEN ({keyword_sql}) THEN 0.5 ELSE 0.0 END) ASC
            LIMIT %s OFFSET %s
        """
        
        params.append(str(query_vector))
        params.extend(keyword_params)
        params.extend([limit, offset])
        
    else:
        query = select_clause + " WHERE 1=1"
        if tag:
            query += " AND EXISTS (SELECT 1 FROM scheme_search_tags st WHERE st.scheme_id = s.scheme_id AND st.tag ILIKE %s)"
            params.append(f"%{tag}%")
            
        query += " ORDER BY like_count DESC LIMIT %s OFFSET %s"
        params.extend([limit, offset])

    cur.execute(query, params)
    schemes = cur.fetchall()
    
    for s in schemes:
        s['avg_rating'] = round(float(s['avg_rating']), 1)
        
    return schemes


# ========== USER PROFILE & INTERACTIONS ==========

@app.get("/user/{user_id}/profile")
def get_user_profile(user_id: str, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT u.user_id, u.email, u.full_name,
               up.birth_date, up.is_govt_employee, up.is_pregnant_or_lactating,
               up.is_farmer, up.owns_cultivable_land, up.is_taxpayer,
               up.is_pensioner_above_10k, up.no_pucca_house, up.rural_required,
               up.annual_income, up.is_sc_st, up.has_bpl_card, up.has_eshram_card,
               up.is_mgnrega_worker, up.is_divyang, up.has_yellow_ration_card,
               up.has_orange_ration_card, up.has_business_plan, up.is_ews,
               up.is_lig, up.is_mig, up.is_woman, up.is_unorganized_worker
        FROM users u
        LEFT JOIN user_profiles up ON u.user_id = up.user_id
        WHERE u.user_id = %s
    """, (user_id,))
    profile = cur.fetchone()
    if not profile:
        raise HTTPException(status_code=404, detail="User not found")
    return profile

@app.put("/user/{user_id}/profile")
def update_user_profile(user_id: str, updates: ProfileUpdate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
    if not cur.fetchone():
        raise HTTPException(status_code=404, detail="User not found")
    if updates.full_name is not None:
        cur.execute("UPDATE users SET full_name = %s WHERE user_id = %s", (updates.full_name, user_id))
    profile_fields = {k: v for k, v in updates.dict(exclude_unset=True).items() if k != 'full_name'}
    if profile_fields:
        keys = list(profile_fields.keys())
        vals = list(profile_fields.values())
        insert_cols = "user_id, " + ", ".join(keys)
        insert_placeholders = "%s, " + ", ".join(["%s"] * len(keys))
        update_clause = ", ".join([f"{k} = EXCLUDED.{k}" for k in keys])
        query = f"""
            INSERT INTO user_profiles ({insert_cols})
            VALUES ({insert_placeholders})
            ON CONFLICT (user_id) DO UPDATE SET {update_clause}
        """
        cur.execute(query, [user_id] + vals)
    db.commit()
    invalidate_user_cache(user_id)
    return {"message": "Profile updated successfully"}

@app.post("/like")
def like_scheme(req: LikeRequest, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT interaction_id FROM user_scheme_interactions WHERE user_id = %s AND scheme_id = %s AND interaction_type = 'like'", (req.user_id, req.scheme_id))
    if cur.fetchone():
        cur.execute("DELETE FROM user_scheme_interactions WHERE user_id = %s AND scheme_id = %s AND interaction_type = 'like'", (req.user_id, req.scheme_id))
        db.commit(); invalidate_user_cache(req.user_id); return {"message": "Like removed"}
    else:
        cur.execute("INSERT INTO user_scheme_interactions (user_id, scheme_id, interaction_type) VALUES (%s, %s, 'like')", (req.user_id, req.scheme_id))
        db.commit(); invalidate_user_cache(req.user_id); return {"message": "Scheme liked"}

def execute_background_save(user_id: str, scheme_id: str):
    if not db_pool: return
    conn = db_pool.getconn()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO user_scheme_interactions (user_id, scheme_id, interaction_type) VALUES (%s, %s, 'save') ON CONFLICT DO NOTHING", (user_id, scheme_id))
        conn.commit()
    finally:
        db_pool.putconn(conn)

@app.post("/save")
def save_scheme(req: LikeRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(execute_background_save, req.user_id, req.scheme_id)
    return {"message": "Scheme save queued"}

@app.get("/user/{user_id}/saved")
def get_saved_schemes(user_id: str, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT s.scheme_id, s.name, s.description_short
        FROM user_scheme_interactions usi
        JOIN schemes s ON usi.scheme_id = s.scheme_id
        WHERE usi.user_id = %s AND usi.interaction_type = 'save'
    """, (user_id,))
    return cur.fetchall()

@app.post("/comment")
def add_comment(req: CommentRequest, db=Depends(get_db)):
    return {"message": "Comment added"}

@app.post("/report")
def report_scheme(req: ReportRequest, db=Depends(get_db)):
    return {"message": "Report submitted"}

@app.get("/user/{user_id}/notifications")
def get_notifications(user_id: str, limit: int = 50, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT notification_id, notification_type, message, is_read, created_at FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT %s", (user_id, limit))
    return cur.fetchall()

@app.put("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("UPDATE notifications SET is_read = true WHERE notification_id = %s", (notification_id,))
    db.commit()
    return {"message": "Marked as read"}

# ========== RAG AI CHATBOT ==========
@app.post("/chat")
def chat_with_ai(req: ChatRequest, db=Depends(get_db)):
    if not embed_model:
        raise HTTPException(status_code=500, detail="Model is still loading, please wait 10 seconds.")

    if not GEMINI_API_KEY:
        return {"reply": "⚠️ Please set GEMINI_API_KEY in your environment to activate the AI assistant."}

    query_embedding = embed_model.encode(req.message).tolist()

    cur = db.cursor()
    cur.execute("""
        SELECT scheme_id, name, description_short, category
        FROM schemes
        WHERE embedding IS NOT NULL
        ORDER BY embedding <=> %s::vector
        LIMIT 3
    """, (str(query_embedding),))
    relevant_schemes = cur.fetchall()

    if not relevant_schemes:
        return {"reply": "I couldn't find matching schemes in our database."}

    context_blocks = [f"- {s['name']}: {s['description_short']}" for s in relevant_schemes]
    context_text = "\n".join(context_blocks)

    system_prompt = (
        "You are SchemeSocial AI, a helpful assistant. Answer the user based ONLY on this data:\n"
        f"{context_text}\n"
    )

    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        chat = model.start_chat(history=[])
        response = chat.send_message(f"{system_prompt}\n\nUser: {req.message}")
        return {"reply": response.text.strip(), "sources": [s['scheme_id'] for s in relevant_schemes]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gemini error: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)