import psycopg2
from sentence_transformers import SentenceTransformer
import json

# --- 1. PUT YOUR NEON DB URL HERE ---
DB_URL = "postgresql://authenticator:npg_FfUP4xrNJ0vy@ep-soft-silence-anhl613h-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"  # Replace

print("🔌 Connecting to Database...")
conn = psycopg2.connect(DB_URL)
cur = conn.cursor()

# Step 1: Ensure we have at least SOME data in the database
cur.execute("SELECT COUNT(*) FROM schemes;")
if cur.fetchone()[0] == 0:
    print("⚠️ Database is completely empty! Inserting student/overseas dummy data...")
    dummy_schemes = [
        {
            "id": "SCH_STUDENT_01", "name": "Padho Pardesh Scheme", "category": "Education", "type": "loan", "jurisdiction": "central",
            "desc": "Interest subsidy on educational loans for overseas studies for students belonging to minority communities.",
            "eligibility": {"benefits": [{"stage": "During Study", "amount": "100% Interest Subsidy"}]}
        },
        {
            "id": "SCH_STUDENT_02", "name": "Dr. Ambedkar Central Sector Scheme", "category": "Education", "type": "loan", "jurisdiction": "central",
            "desc": "Interest subsidy on educational loans for overseas studies for OBC and EBC students.",
            "eligibility": {"benefits": [{"stage": "Overseas Masters/Phd", "amount": "Full Interest Subsidy"}]}
        },
        {
            "id": "SCH_FARMER_01", "name": "PM Kisan Samman Nidhi", "category": "Agriculture", "type": "subsidy", "jurisdiction": "central",
            "desc": "Financial benefit of Rs. 6000 per year to all landholding farmer families.",
            "eligibility": {"benefits": [{"stage": "Annually", "amount": "₹6,000"}]}
        }
    ]
    for s in dummy_schemes:
        cur.execute(
            "INSERT INTO schemes (scheme_id, name, category, scheme_type, jurisdiction, description_short, eligibility_json) VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (s["id"], s["name"], s["category"], s["type"], s["jurisdiction"], s["desc"], json.dumps(s["eligibility"]))
        )
    conn.commit()

# Step 2: Generate AI Vectors
print("🧠 Loading AI Model (this takes a few seconds)...")
model = SentenceTransformer('all-MiniLM-L6-v2')

print("🔍 Scanning database for schemes missing AI vectors...")
cur.execute("SELECT scheme_id, name, description_short FROM schemes WHERE embedding IS NULL;")
missing_vectors = cur.fetchall()

if not missing_vectors:
    print("✅ All schemes already have AI embeddings!")
else:
    print(f"⚙️ Generating vectors for {len(missing_vectors)} schemes...")
    for row in missing_vectors:
        scheme_id, name, desc = row
        text_to_embed = f"{name or ''}. {desc or ''}"
        
        # Create the mathematical array
        embedding = model.encode(text_to_embed).tolist()
        
        # Update the row in Postgres
        cur.execute(
            "UPDATE schemes SET embedding = %s::vector WHERE scheme_id = %s",
            (str(embedding), scheme_id)
        )
    conn.commit()
    print(f"✅ Successfully generated and saved {len(missing_vectors)} embeddings!")

# Step 3: Final Verification
cur.execute("SELECT COUNT(*) FROM schemes WHERE embedding IS NOT NULL;")
ready_count = cur.fetchone()[0]
print(f"🚀 Total schemes ready for AI Semantic Search: {ready_count}")

cur.close()
conn.close()