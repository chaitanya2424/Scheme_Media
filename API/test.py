import psycopg2
from psycopg2.extras import RealDictCursor

# ========== CONFIGURATION ==========
DB_URL = "postgresql://authenticator:npg_FfUP4xrNJ0vy@ep-soft-silence-anhl613h-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"  # Replace


# Use a real user_id from your database (Anita's fixed UUID from earlier)
TEST_USER_ID = "11111111-1111-1111-1111-111111111111"

def test_eligibility_matching():
    print("\n=== 1. Testing eligibility-based recommendations ===")
    try:
        conn = psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)
        cur = conn.cursor()
        
        # First, check if user_matches_scheme function exists
        cur.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_proc WHERE proname = 'user_matches_scheme'
            )
        """)
        func_exists = cur.fetchone()['exists']
        
        if not func_exists:
            print("❌ Function 'user_matches_scheme' does not exist in the database.")
            print("   Please create it using the SQL provided earlier.")
            return
        
        # Query using the function
        cur.execute("""
            SELECT s.scheme_id, s.name
            FROM schemes s
            WHERE user_matches_scheme(%s, s.scheme_id) = true
            LIMIT 10
        """, (TEST_USER_ID,))
        
        results = cur.fetchall()
        if results:
            print(f"✅ Found {len(results)} eligible schemes:")
            for row in results:
                print(f"   - {row['scheme_id']}: {row['name']}")
        else:
            print("⚠️ No eligible schemes found for this user. Check user profile attributes.")
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error: {e}")

def test_content_based_similarity():
    print("\n=== 2. Testing content-based similarity (using embeddings) ===")
    try:
        conn = psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)
        cur = conn.cursor()
        
        # Pick a random scheme that has an embedding
        cur.execute("""
            SELECT scheme_id FROM schemes WHERE embedding IS NOT NULL LIMIT 1
        """)
        ref = cur.fetchone()
        if not ref:
            print("❌ No schemes with embeddings found.")
            return
        ref_id = ref['scheme_id']
        
        # Find similar schemes
        cur.execute("""
            SELECT scheme_id, name, 
                   1 - (embedding <=> (SELECT embedding FROM schemes WHERE scheme_id = %s)) AS similarity
            FROM schemes
            WHERE scheme_id != %s AND embedding IS NOT NULL
            ORDER BY similarity DESC
            LIMIT 5
        """, (ref_id, ref_id))
        
        results = cur.fetchall()
        if results:
            print(f"✅ Schemes similar to {ref_id}:")
            for row in results:
                print(f"   - {row['scheme_id']}: {row['name']} (similarity: {row['similarity']:.3f})")
        else:
            print("⚠️ No similar schemes found.")
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error: {e}")

def test_collaborative_filtering():
    print("\n=== 3. Testing collaborative filtering (users who liked similar schemes) ===")
    try:
        conn = psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)
        cur = conn.cursor()
        
        # Check if there are at least 2 users with likes
        cur.execute("""
            SELECT COUNT(DISTINCT user_id) FROM user_scheme_interactions WHERE interaction_type = 'like'
        """)
        like_users = cur.fetchone()['count']
        if like_users < 2:
            print("⚠️ Need at least 2 users with likes for collaborative filtering. Add more interactions.")
            return
        
        # Simplified collaborative filtering: find schemes liked by users who liked the same schemes as our test user
        cur.execute("""
            WITH user_likes AS (
                SELECT scheme_id FROM user_scheme_interactions 
                WHERE user_id = %s AND interaction_type = 'like'
            ),
            similar_users AS (
                SELECT DISTINCT user_id
                FROM user_scheme_interactions
                WHERE scheme_id IN (SELECT scheme_id FROM user_likes)
                  AND user_id != %s
                  AND interaction_type = 'like'
            )
            SELECT s.scheme_id, s.name, COUNT(*) AS score
            FROM user_scheme_interactions usi
            JOIN schemes s ON usi.scheme_id = s.scheme_id
            WHERE usi.user_id IN (SELECT user_id FROM similar_users)
              AND usi.interaction_type = 'like'
              AND usi.scheme_id NOT IN (SELECT scheme_id FROM user_likes)
            GROUP BY s.scheme_id, s.name
            ORDER BY score DESC
            LIMIT 5
        """, (TEST_USER_ID, TEST_USER_ID))
        
        results = cur.fetchall()
        if results:
            print("✅ Collaborative filtering recommendations:")
            for row in results:
                print(f"   - {row['scheme_id']}: {row['name']} (liked by {row['score']} similar users)")
        else:
            print("⚠️ No collaborative filtering results. Add more likes from multiple users.")
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error: {e}")

def test_direct_eligibility_without_function():
    print("\n=== 4. (Fallback) Direct JSON query - schemes where is_farmer must be true ===")
    try:
        conn = psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)
        cur = conn.cursor()
        
        # Check user's farmer status
        cur.execute("SELECT is_farmer FROM user_profiles WHERE user_id = %s", (TEST_USER_ID,))
        user = cur.fetchone()
        if not user:
            print("❌ User profile not found.")
            return
        
        is_farmer = user['is_farmer']
        print(f"User is_farmer = {is_farmer}")
        
        if is_farmer:
            cur.execute("""
                SELECT scheme_id, name
                FROM schemes
                WHERE eligibility_json->'must_match_all'->>'is_farmer' = 'true'
                LIMIT 5
            """)
            results = cur.fetchall()
            if results:
                print("✅ Schemes requiring farmer = true:")
                for row in results:
                    print(f"   - {row['scheme_id']}: {row['name']}")
            else:
                print("⚠️ No schemes require is_farmer = true.")
        else:
            print("ℹ️ User is not a farmer. Skipping this check.")
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    print(f"Testing recommendations for user_id: {TEST_USER_ID}")
    test_eligibility_matching()
    test_content_based_similarity()
    test_collaborative_filtering()
    test_direct_eligibility_without_function()