# SchemeMedia

SchemeMedia is a government-schemes discovery app with a FastAPI backend and a static frontend.

## Features
- Personalized scheme recommendations
- Semantic search for government schemes
- AI chatbot assistance
- Scheme detail view and basic interaction flows

## Project structure
- API/ - FastAPI backend
- Database/ - database scripts and seed data
- Frontend/ - static web client

## Prerequisites
- Python 3.10+
- pip
- PostgreSQL database with the expected schema

## Backend setup
1. Create and activate a virtual environment
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. Install dependencies
   ```bash
   pip install fastapi uvicorn psycopg2-binary sentence-transformers google-generativeai
   ```
3. Set environment variables
   ```bash
   set DATABASE_URL=postgresql://user:password@host:5432/dbname
   set GEMINI_API_KEY=your_key_here
   ```
4. Run the API
   ```bash
   cd API
   python main.py
   ```

## Frontend setup
Open [Frontend/index.html](Frontend/index.html) in a browser, or serve the folder with a simple static server.

## Notes
- The frontend expects the API to be available at http://localhost:8000.
- Database-backed features require a configured PostgreSQL instance and the matching schema.
