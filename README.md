# CreatorPay AI (Version 1.0 MVP)

CreatorPay AI is a SaaS platform for content creators, influencers, freelancers, and agencies to track brand collaborations, monitor pending and overdue payments, and generate human-reviewed AI follow-up messages via Email (Resend) or WhatsApp (Twilio).

> **Core Design Rule:** Rules decide *what* to do; AI only decides *how* to say it. Nothing is ever sent automatically without creator approval.

## Architecture

- **Backend (`backend/`)**: FastAPI (Python 3.11+), SQLAlchemy 2.0 (async) + Alembic migrations, PostgreSQL 15+ (with SQLite zero-setup fallback for local learning), Redis 7 (with in-memory fallback for local learning), JWT (HS256) + bcrypt (cost 12), APScheduler daily 10:00 IST worker.
  - Strict layered layout: `Router → Service → Repository → Database`.
- **Frontend (`frontend/`)**: Next.js 14 (App Router) + TypeScript, Tailwind CSS, TanStack React Query v5, React Hook Form + Zod.
- **Integrations**: Anthropic Claude or OpenAI (with deterministic template fallback for all 5 tone tiers × 2 channels), Resend (Email), Twilio (WhatsApp).

## Quick Start (Zero-Setup Local Mode)

No Docker, PostgreSQL, or Redis installation required to start learning or testing locally.

### 1. Run Backend API
```bash
cd backend
cp .env.example .env # already created if set up
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```
- Interactive OpenAPI docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 2. Run Daily Scheduler Manually (Dev)
```bash
cd backend
.venv/bin/python -m app.jobs.daily_scan --force
```
Or run the continuous 10:00 IST worker:
```bash
cd backend
.venv/bin/python -m app.jobs.scheduler
```

### 3. Run Frontend App
```bash
cd frontend
npm run dev
```
Open `http://localhost:3000` to register an account, add collaborations, record partial or full payments, and generate/review/send AI follow-up drafts.

## Production / Full Docker Stack (PostgreSQL + Redis)

1. Update `backend/.env` with real keys:
   - `JWT_SECRET_KEY` (256-bit secret)
   - `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`
   - `RESEND_API_KEY` and `RESEND_FROM_EMAIL`
   - `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`
   - Set `DEV_MOCK_PROVIDERS=false`
2. Start all services:
   ```bash
   docker compose up --build
   ```

## Running Tests

### Backend (`pytest`)
```bash
cd backend
.venv/bin/pytest -v
```

### Frontend (`vitest` & production build check)
```bash
cd frontend
npm test
npm run build
```
