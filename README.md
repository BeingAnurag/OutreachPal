# OutreachPal

Personal outreach automation for drafting or sending emails with Gmail, using a local FastAPI backend and a Next.js dashboard.

## Architecture
- Frontend: Next.js dashboard (deployable to Vercel)
- Backend: FastAPI local server (never deployed to Vercel)
- Storage: Local filesystem only (no database)

## Folder structure
- frontend/ — Next.js dashboard
- backend/ — FastAPI server, local storage
- .github/ — project instructions

## Core features
- Draft-first email workflow
- Send mode requires explicit confirmation
- Templates with variables like {{name}} and {{company}}
- Resume upload persisted across sessions
- Quick Send (paste emails) and Sheet Upload (CSV/Excel)
- Lightweight logs, duplicate prevention, rate limiting

## API contracts (backend)
Base URL: http://localhost:8000

- GET /api/health
- GET /api/templates
- POST /api/templates
- GET /api/templates/{id}
- PUT /api/templates/{id}
- DELETE /api/templates/{id}
- GET /api/resume
- POST /api/resume (multipart file)
- POST /api/preview
- POST /api/recipients/parse (multipart file)
- POST /api/emails/draft
- POST /api/emails/send (requires confirm=true)
- GET /api/logs

## Data flow
### Quick Send (no sheet)
1. Paste recipients in the dashboard.
2. Choose template and edit subject/body.
3. Preview.
4. Create drafts or send (with confirmation).

### Structured Bulk (sheet upload)
1. Upload CSV/Excel.
2. Map columns to email/name/company (optional fields).
3. Validate rows, skip invalid/duplicates.
4. Preview.
5. Create drafts or send (with confirmation).

## Setup
### Backend (local)
1. Create a Python environment.
2. Install requirements from backend/requirements.txt.
3. Create backend/.env from backend/.env.example.
4. Run the FastAPI server locally.

### Frontend (Vercel-ready)
1. Install dependencies in frontend/.
2. Create frontend/.env.local from frontend/.env.example.
3. Run the Next.js dev server locally.

## Gmail OAuth (local only)
OutreachPal uses Gmail API for drafts/sending.
You must create OAuth credentials and store them locally.

Required files/vars:
- A Google OAuth client JSON file (default path: backend/credentials/gmail_oauth.json, set in OUTREACHPAL_GMAIL_CREDENTIALS_PATH)
- A token file generated during first OAuth run (OUTREACHPAL_GMAIL_TOKEN_PATH)

## Environment variables
See:
- backend/.env.example
- frontend/.env.example

## GitHub + Vercel readiness
- Sensitive files are gitignored.
- Frontend can be deployed to Vercel.
- Backend remains local only.
"# OutreachPal" 
