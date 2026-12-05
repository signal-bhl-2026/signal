# Setup and Development

## Prerequisites

- Python 3.12+ (developed on 3.13)
- Node.js 20+ and npm
- PostgreSQL 15+

## Backend Setup

1. Create and activate a virtual environment, then install dependencies:

```powershell
cd backend
python -m venv ..\venv
..\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Configure environment variables by copying `backend/.env.example` to `backend/.env`:

```env
POSTGRES_DB=bhl
POSTGRES_USER=bhl_user
POSTGRES_PASSWORD=your-local-password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Optional: required for Groq AI summaries (falls back to deterministic digest if omitted)
GROQ_API_KEY=your-groq-api-key
# Optional: override default Groq model (default: openai/gpt-oss-20b)
# GROQ_MODEL=openai/gpt-oss-20b
```

3. Run database migrations:

```powershell
python manage.py migrate
```

4. Import Polish location data (optional, depending on available datasets):

```powershell
python manage.py import_teryt
python manage.py import_osm_areas
python manage.py import_prng_areas
```

5. Seed sample crisis reports (optional):

```powershell
python manage.py seed_posts --clear --seed 42
```

Options:
- `--clear`: Deletes existing posts before seeding.
- `--seed N`: Reproducible timestamps.
- `--jitter N`: Maximum random extra minutes added to each post's age (default: `5`).

6. Start the development server:

```powershell
python manage.py runserver
```

The API will be available at `http://127.0.0.1:8000/api/`.

## Frontend Setup

1. Install dependencies:

```powershell
cd frontend
npm install
```

2. Configure API base URL if needed (see `frontend/.env.example`).

3. Start the Vite development server:

```powershell
npm run dev
```

4. Build for production:

```powershell
npm run build
```

## Running Tests

### Backend API and Location Tests

```powershell
cd backend
python manage.py test
```

### AI Service Tests

```powershell
cd backend
python manage.py test posts.test_ai_report -v 2
```

- Structural, fallback, prompt, and single-load tests run completely offline.
- Real-model semantic matching tests (`SemanticMatchingTests`) run automatically when `sentence-transformers` is installed and `paraphrase-multilingual-MiniLM-L12-v2` is cached locally; otherwise they are skipped without triggering a download.

### Frontend Lint and Type Check

```powershell
cd frontend
npm run lint
npm run build
```
