import psycopg2
from sentence_transformers import SentenceTransformer
import json

# 1. PUT YOUR NEON DB URL HERE
DB_URL = "postgresql://authenticator:npg_FfUP4xrNJ0vy@ep-soft-silence-anhl613h-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"  # Replace

# 2. Load the exact same AI model your backend uses
print("Loading AI Model...")
model = SentenceTransformer('all-MiniLM-L6-v2')

# 3. Create some dummy schemes
schemes = [
    {
        "id": "SCH_STUDENT_01",
        "name": "Padho Pardesh Scheme",
        "category": "Education",
        "type": "loan",
        "desc": "Interest subsidy on educational loans for overseas studies for students belonging to minority communities.",
        "jurisdiction": "central",
        "eligibility": {"benefits": [{"stage": "During Study", "amount": "100% Interest Subsidy"}]}
    },
    {
        "id": "SCH_STUDENT_02",
        "name": "Dr. Ambedkar Central Sector Scheme",
        "category": "Education",
        "type": "loan",
        "desc": "Interest subsidy on educational loans for overseas studies for OBC and EBC students.",
        "jurisdiction": "central",
        "eligibility": {"benefits": [{"stage": "Overseas Masters/Phd", "amount": "Full Interest Subsidy"}]}
    },
    {
        "id": "SCH_FARMER_01",
        "name": "PM Kisan Samman Nidhi",
        "category": "Agriculture",
        "type": "subsidy",
        "desc": "Financial benefit of Rs. 6000 per year to all landholding farmer families.",
        "jurisdiction": "central",
        "eligibility": {"benefits": [{"stage": "Annually", "amount": "₹6,000"}]}
    }
]

print("Connecting to Database...")
conn = psycopg2.connect(DB_URL)
cur = conn.cursor()

print("Inserting schemes and generating AI Vectors...")
for s in schemes:
    # We combine the name and description so the AI understands the full context
    text_to_embed = f"{s['name']}. {s['desc']}"
    
    # Generate the 384-dimensional mathematical vector
    embedding = model.encode(text_to_embed).tolist()
    
    # Insert into the database
    cur.execute("""
        INSERT INTO schemes (scheme_id, name, category, scheme_type, jurisdiction, description_short, eligibility_json, embedding)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (scheme_id) DO UPDATE 
        SET embedding = EXCLUDED.embedding, description_short = EXCLUDED.description_short;
    """, (
        s["id"], s["name"], s["category"], s["type"], s["jurisdiction"], 
        s["desc"], json.dumps(s["eligibility"]), embedding
    ))

conn.commit()
cur.close()
conn.close()

print("✅ Success! 3 new schemes added with AI Embeddings. Go test your search!")