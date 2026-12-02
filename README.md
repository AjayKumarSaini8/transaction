# Transaction Import & Approval System

A full-stack Maker-Checker transaction CSV import and batch approval web application built with **React (Vite)**, **FastAPI**, and **PostgreSQL**.

## Features

- **Maker CSV Upload (`POST /upload`)**: Upload a CSV file (`transaction_id, customer_name, account_number, amount`), validate each row, store valid rows as `PENDING`, and return detailed error reasons for rejected rows.
- **Validation Rules**:
  - All fields (`transaction_id`, `customer_name`, `account_number`, `amount`) are mandatory.
  - `amount` must be a finite number strictly greater than `0`.
  - `transaction_id` must be unique both within the uploaded CSV (bonus duplicate detection) and across existing records in the database.
- **Checker Batch Review & Approval (`GET /batches`, `GET /batches/{id}`, `POST /batches/{id}/approve`)**:
  - View uploaded batches with total, valid, invalid, pending, and authorized transaction counts.
  - Inspect individual transactions inside a batch.
  - Approve a `PENDING` batch to transition all its pending transactions to `AUTHORIZED`.
- **Audit Trail (`GET /audit-logs`)**: Records every `BATCH_UPLOADED` and `BATCH_APPROVED` event with actor and timestamp.
- **Interactive Swagger UI (`/docs`)**: Automatically generated OpenAPI documentation via FastAPI.
- **Unit & Integration Tests**: Automated `pytest` suite covering validation, duplicates, approval workflow, and audit logs.

---

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI routes, CORS, lifespan, Swagger config
│   │   ├── config.py              # Environment & DATABASE_URL normalization
│   │   ├── database.py            # SQLAlchemy engine & session dependency
│   │   ├── models.py              # Batch, Transaction, AuditLog ORM models
│   │   ├── schemas.py             # Pydantic response & request schemas
│   │   └── services/
│   │       └── csv_importer.py    # CSV parsing & row validation logic
│   ├── tests/
│   │   └── test_api.py            # Pytest suite
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js          # Fetch wrapper using VITE_API_BASE_URL
│   │   ├── components/            # DashboardStats, UploadSection, BatchesTable, etc.
│   │   ├── App.jsx
│   │   └── App.css
│   ├── .env.example
│   ├── package.json
│   └── vercel.json
├── sample_transactions.csv        # Sample CSV (5 valid rows + 3 invalid rows to test error handling)
└── render.yaml                    # Render free-tier Blueprint for FastAPI
```

---

## Database Schema

- **`batches`** (`Batch`): `id`, `filename`, `uploaded_by`, `status` (`PENDING` | `AUTHORIZED`), `total_rows`, `valid_count`, `invalid_count`, `created_at`, `approved_at`, `approved_by`
- **`transactions`** (`Transaction`): `id`, `batch_id` (FK -> `batches.id`), `transaction_id` (unique), `customer_name`, `account_number`, `amount`, `status` (`PENDING` | `AUTHORIZED`), `created_at`
- **`audit_logs`** (`AuditLog`): `id`, `batch_id` (FK -> `batches.id`), `action`, `actor`, `details`, `created_at`

---

## Required API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/upload` | Upload CSV (`multipart/form-data`), validate rows, store valid rows as `PENDING` |
| `GET` | `/batches` | List all uploaded batches with transaction status counts |
| `GET` | `/batches/{id}` | Get batch summary and all transactions in the batch |
| `POST` | `/batches/{id}/approve` | Approve batch and update all `PENDING` transactions to `AUTHORIZED` |
| `GET` | `/audit-logs` | Retrieve chronological upload and approval audit logs |
| `GET` | `/health` | Health check endpoint (`SELECT 1`) |

---

## Local Setup

### 1. Backend (FastAPI + PostgreSQL / SQLite fallback)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Configure `backend/.env` (optional for local dev — if `DATABASE_URL` is omitted, it falls back to `sqlite:///./local_dev.db`; for PostgreSQL set `DATABASE_URL`):

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/tx_import_db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Run the API server:

```bash
uvicorn app.main:app --reload --port 8000
```

- API: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`

Run backend tests:

```bash
pytest -v
```

### 2. Frontend (React + Vite)

Requires Node.js 18+:

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

---

## Sample CSV

Upload [`sample_transactions.csv`](./sample_transactions.csv) from the Maker panel:
- Rows 2–6 (`TXN-1001` to `TXN-1005`) are valid and stored as `PENDING`.
- Row 7 (`TXN-1006`) fails because `amount` is `0`.
- Row 8 (`TXN-1007`) fails because `customer_name` is missing.
- Row 9 (`TXN-1001`) fails because `transaction_id` is a duplicate within the CSV.

---

## 100% Free Cloud Deployment Guide (PostgreSQL + FastAPI + React)

You can deploy all three layers completely free (no credit card required for Neon + Vercel + Render free web service):

### Step 1: Free PostgreSQL on [Neon](https://neon.tech) (or [Supabase](https://supabase.com))
1. Sign up for a free Neon account and create a new project/database.
2. Copy the **Connection String** (e.g. `postgresql://user:pass@ep-xxxx.aws.neon.tech/neondb?sslmode=require`).
   *(Note: Neon's free tier does not expire after 30 days, unlike Render's free Postgres.)*

### Step 2: Free FastAPI Backend on [Render](https://render.com)
1. Push this repository to GitHub.
2. In Render, click **New + -> Blueprint** (uses `render.yaml`) or **New + -> Web Service**:
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type**: `Free`
3. Add Environment Variables:
   - `DATABASE_URL` = your Neon PostgreSQL connection string
   - `CORS_ORIGINS` = `*` initially (then update to your exact Vercel URL, e.g. `https://your-app.vercel.app`)
4. Deploy and verify `https://<your-render-service>.onrender.com/health` and `/docs`.

### Step 3: Free React Frontend on [Vercel](https://vercel.com) (or Netlify)
1. In Vercel, click **Add New -> Project** and import the same GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Framework Preset: `Vite` (Build Command: `npm run build`, Output Directory: `dist`).
4. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com` (no trailing slash).
5. Deploy! Then set `CORS_ORIGINS` on Render to your Vercel URL (e.g. `https://your-app.vercel.app`) for tight CORS security.
