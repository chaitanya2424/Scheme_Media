import psycopg2
from sentence_transformers import SentenceTransformer


DB_URL = "postgresql://authenticator:npg_FfUP4xrNJ0vy@ep-soft-silence-anhl613h-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"  # Replace


model = SentenceTransformer('all-MiniLM-L6-v2')

conn = psycopg2.connect(DB_URL)
cur = conn.cursor()

# Fetch schemes without embeddings (or all if you want to regenerate)
cur.execute("""
    SELECT s.scheme_id, s.name, s.description_short, s.category,
           COALESCE((SELECT array_agg(tag) FROM scheme_search_tags WHERE scheme_id = s.scheme_id), ARRAY[]::text[]) as tags
    FROM schemes s
    WHERE s.embedding IS NULL
""")

rows = cur.fetchall()
print(f"Generating embeddings for {len(rows)} schemes...")

for scheme_id, name, desc, category, tags in rows:
    # Build text representation
    tags_text = " ".join(tags) if tags else ""
    text = f"{name} {desc or ''} {category or ''} {tags_text}"
    
    # Generate embedding (list of floats)
    emb = model.encode(text).tolist()
    
    # Update database
    cur.execute("UPDATE schemes SET embedding = %s WHERE scheme_id = %s", (emb, scheme_id))
    print(f"Updated {scheme_id}")

conn.commit()
cur.close()
conn.close()
print("All embeddings generated!")