# Thai Creator Intelligence Platform

Thailand-wide influencer discovery, brand-relationship intelligence and marketing opportunities.

**Current stage: Phase 1 — Working MVP (complete).** See [`STATUS.md`](STATUS.md) for what is done and what comes next.

> All data in this version is **fictional mock data** (names end in `[MOCK]`, links go to `example.com`).
> No real creator, brand or relationship is included. Real data arrives in Phase 3 through approved providers.

---

## What's inside

```
thai-creator-intel/
├── backend/                  Python API (FastAPI) — the "brain" and the database
│   ├── app/
│   │   ├── main.py           Starts the API
│   │   ├── config.py         Reads settings from environment variables
│   │   ├── models.py         The 18 database tables
│   │   ├── schemas.py        Checks every input before it is saved
│   │   ├── services.py       Business rules (evidence rules, search, tiers)
│   │   ├── tiers.py          Nano/Micro/Mid/Macro/Mega — calculated, never stored
│   │   ├── auth.py           Logins and role permissions
│   │   ├── routers/          API endpoints (creators, brands, relationships…)
│   │   ├── providers/        Data-provider plug-ins (mock now; Meta/Modash/… later)
│   │   ├── reference/        All 77 Thai provinces in English + Thai
│   │   └── seed.py           Fictional mock data
│   ├── alembic/versions/     Database migrations (0001 tables, 0002 security)
│   └── tests/                52 automated tests
├── frontend/                 Web dashboard (Next.js + TypeScript + Tailwind)
│   ├── app/                  One folder per page
│   ├── components/           Reusable UI pieces
│   └── lib/api.ts            Talks to the backend
├── STATUS.md                 Progress record (completed / pending stages)
└── docs/DATABASE.md          Database schema explained
```

---

## Setup on your computer (about 15 minutes, once)

You need three free programs. Install them first:

| Program | Download | Check it worked (type in a terminal) |
|---|---|---|
| Python 3.11 or newer | https://www.python.org/downloads/ — on Windows tick **"Add python.exe to PATH"** | `python --version` |
| Node.js 20 or newer (LTS) | https://nodejs.org | `node --version` |
| Git (optional now, needed in Phase 2) | https://git-scm.com | `git --version` |

**What is "a terminal"?** On Windows: press the Windows key, type **PowerShell**, press Enter.
On Mac: open **Terminal** from Applications → Utilities.

### Step 1 — Unzip the project
Unzip `thai-creator-intel.zip`, for example into `Documents`. You now have a folder `Documents\thai-creator-intel`.

### Step 2 — Set up the backend (Terminal window #1)

Type these lines one at a time and press Enter after each.

**Windows (PowerShell):**
```powershell
cd $HOME\Documents\thai-creator-intel\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
alembic upgrade head
```
> If PowerShell says "running scripts is disabled", run this once, then repeat the Activate line:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**Mac:**
```bash
cd ~/Documents/thai-creator-intel/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
```

What these do: create a private Python space for this project (`venv`), install the libraries, create your settings file (`.env`), and build the database tables (`alembic upgrade head`).

### Step 3 — Run the tests (same window)
```
python -m pytest
```
You should see **52 passed**. If anything fails, stop and send me the output.

### Step 4 — Start the backend (same window — leave it open)
```
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs in your browser. That is the interactive API documentation.
The first start loads the mock data automatically.

### Step 5 — Start the dashboard (open a NEW terminal window, #2)

**Windows:**
```powershell
cd $HOME\Documents\thai-creator-intel\frontend
npm install
copy .env.example .env.local
npm run dev
```
**Mac:**
```bash
cd ~/Documents/thai-creator-intel/frontend
npm install
cp .env.example .env.local
npm run dev
```

Open **http://localhost:3000**. You now have the dashboard running. 🎉

**Next time** you only need: window #1 → `cd …\backend`, activate the venv, `uvicorn app.main:app --reload`; window #2 → `cd …\frontend`, `npm run dev`.

To stop either one: click the window and press `Ctrl + C`.

---

## Environment variables

Settings live in `backend/.env` and `frontend/.env.local`. These files are **never** uploaded to GitHub (see `.gitignore`).

| Variable | Where | Needed from | What it is |
|---|---|---|---|
| `ENVIRONMENT` | backend | now | `development` or `production` |
| `DATABASE_URL` | backend | now | Local: `sqlite:///./dev.db`. Phase 2: your Supabase connection string |
| `AUTH_MODE` | backend | now | `dev` (automatic local admin) or `supabase` (real logins) |
| `CORS_ORIGINS` | backend | now | Dashboard address(es) allowed to call the API |
| `SEED_MOCK_DATA` | backend | now | `true` loads fictional demo data into an empty database |
| `SUPABASE_URL`, `SUPABASE_JWT_SECRET` | backend | Phase 2 | From Supabase → Project Settings → API |
| `OPENAI_API_KEY` | backend | Phase 5 | Leave empty until AI features |
| `MODASH_API_KEY` etc. | backend | Phase 3 | Leave empty until a provider is approved |
| `NEXT_PUBLIC_API_URL` | frontend | now | Backend address. Never put secrets in `NEXT_PUBLIC_` variables |

**Safety locks built in:** the backend refuses to start with `ENVIRONMENT=production` unless real logins (`AUTH_MODE=supabase`) and a PostgreSQL database are configured.

---

## Database connection

- **Now:** a local SQLite file (`backend/dev.db`). No account is needed.
- **Phase 2 (Supabase):** create a free Supabase project, copy its connection string into `DATABASE_URL`, and run `alembic upgrade head`. The same migrations build the same 18 tables on PostgreSQL, and **Row Level Security** is switched on for every table. That blocks Supabase's public API, so data can only be reached through our backend, which checks roles and writes audit logs.
  Never paste your database password into a chat; put it only in `.env`.

Migrations and the full test suite have been verified on PostgreSQL 16 as well as SQLite.

---

## The rules this platform enforces (in code, with tests)

- **Evidence or nothing.** Every brand relationship requires a source URL, source platform, evidence excerpt, evidence type, confidence, verification status and permission status.
- **Types can't be faked.** The server rejects evidence that doesn't fit the claim: a tag/mention can never become a *collaboration* or a *follow*; a *follow* needs creator-consented or licensed-provider data (a following **count** is not a following **list**); a *wishlist* needs an explicit statement; a gifted product can't be recorded as a paid partnership.
- **"Confirmed" needs confidence ≥ 0.8.** Uncertain items stay in *Needs review* for a human.
- **Tiers are calculated** from the stored follower count, so changing thresholds in Settings updates everyone instantly.
- **Business contacts only**, each with the public page where it was found. Personal contact types are rejected.
- **Nationality** can only be stored together with a lawful source. It is never guessed.
- **Every change is audit-logged.** Deleting a creator removes all their data (PDPA erasure).
- **Roles:** Super Admin (everything), Researcher (add/verify research), Marketing Manager (campaigns/reports — Phase 6), Viewer (read-only).
- **Mock / verified / unverified / estimated** labels are shown on every record. Estimated reach can never be labelled "verified".
