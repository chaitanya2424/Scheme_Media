# SchemeMedia

A modern platform for discovering, exploring, and understanding government schemes in India through a fast, user-friendly experience.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)
![License](https://img.shields.io/badge/License-MIT-green)

## Overview
SchemeMedia combines a lightweight backend, a responsive frontend, and AI-assisted search to help users find relevant government schemes based on their profile and needs.

## Key Features
- Personalized scheme recommendations
- Semantic and keyword-based scheme search
- AI-powered assistant for scheme discovery
- Detailed scheme information and interaction flows
- Clean, mobile-friendly interface

## Project Structure
- [API](API) — FastAPI backend and application routes
- [Database](Database) — data, embeddings, and seed scripts
- [Frontend](Frontend) — static web client for browsing the experience

## Getting Started

### Prerequisites
- Python 3.10+
- pip
- A PostgreSQL database with the expected schema

### 1. Clone the repository
```bash
git clone https://github.com/chaitanya2424/Scheme_Media.git
cd Scheme_Media
```

### 2. Set up a virtual environment
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Create a `.env` file or set the variables in your shell:
```bash
set DATABASE_URL=postgresql://user:password@host:5432/database
set GEMINI_API_KEY=your_gemini_api_key_here
```

### 5. Run the backend
```bash
cd API
python main.py
```

### 6. Open the frontend
Open [Frontend/index.html](Frontend/index.html) in a browser, or serve the folder with a simple static server.

## Notes
- The frontend expects the API to be available at http://localhost:8000.
- Database-backed features require a configured PostgreSQL instance and matching schema.

## License
This project is licensed under the [MIT License](LICENSE).
