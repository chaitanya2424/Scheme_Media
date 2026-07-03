import json
import psycopg2
from psycopg2.extras import Json

# ========== CONFIGURATION ==========
DB_URL = "postgresql://authenticator:npg_FfUP4xrNJ0vy@ep-soft-silence-anhl613h-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"  # Replace
JSON_FILE = "schemes.json"

# Connect
conn = psycopg2.connect(DB_URL)
cur = conn.cursor()
cur.execute("SELECT current_user;")
print("Connected as:", cur.fetchone()[0])

# Load JSON
with open(JSON_FILE, 'r', encoding='utf-8') as f:
    schemes = json.load(f)

# Insert each scheme
for scheme in schemes:
    scheme_id = scheme['scheme_id']
    name = scheme['name']
    ministry = scheme.get('ministry')
    category = scheme.get('category')
    scheme_type = scheme.get('scheme_type')
    jurisdiction = scheme.get('jurisdiction')
    state_code = scheme.get('state_code')
    description_short = scheme.get('description_short')
    eligibility_json = scheme['eligibility_json']
    search_tags = eligibility_json.get('search_tags', [])
    
    # Insert into schemes
    cur.execute("""
        INSERT INTO schemes (
            scheme_id, name, ministry, category, scheme_type, jurisdiction,
            state_code, description_short, eligibility_json
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (scheme_id) DO UPDATE SET
            name = EXCLUDED.name,
            eligibility_json = EXCLUDED.eligibility_json;
    """, (scheme_id, name, ministry, category, scheme_type, jurisdiction,
          state_code, description_short, Json(eligibility_json)))
    
    # Insert tags
    for tag in search_tags:
        cur.execute("""
            INSERT INTO scheme_search_tags (scheme_id, tag)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING;
        """, (scheme_id, tag))
    
    print(f"Inserted: {scheme_id}")

conn.commit()
cur.close()
conn.close()
print("All schemes loaded successfully!")