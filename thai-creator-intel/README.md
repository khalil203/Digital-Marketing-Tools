# Thai Creator Intelligence Platform

Thailand-wide influencer discovery, documented creator↔brand relationships, campaign matching and CRM.

**Status: all 7 phases built and tested (89 automated tests on SQLite and PostgreSQL).**
Not deployed yet — see [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). Progress record: [`STATUS.md`](STATUS.md).

> The demo data is **fictional** (names end in `[MOCK]`, links go to `example.com`). No real creator,
> brand or relationship is included. Mock data is switched off automatically in production.

---

## What it does

| Area | What you get |
|---|---|
| **Creator Database** | Search Thai creators by name/@username (Thai or English), platform, tier, region, all 77 provinces, category, language, followers, engagement, business contact, brand relationship. CSV export. Notes and saved lists. |
| **Creator Discovery** | Official YouTube Data API and Instagram Business Discovery (switched on only after keys are set **and** you approve them), plus a public **creator submission form** (`/submit`) for nano and local creators. |
| **Brand Database & Relationships** | Four separate relationship types (follows, collaborated, wishlist, mentioned). Every one needs a source URL and an excerpt, and the server rejects evidence that doesn't support the claim. |
| **Brand Intelligence** | Verification queue; public web research that reads a public page (respecting robots.txt) and suggests brand mentions for human review; creator submission review. |
| **Opportunities** | Brand-affinity predictions with every point explained and kept apart from observed facts. |
| **Campaign Research** | Campaign brief → transparent 0–100 match score per creator (7 factors) → shortlist → Excel/CSV/PDF report → brand-facing proposal PDF. |
| **Contact Database & CRM** | Public business contacts with sources. An outreach pipeline with AI drafts that a person must approve. The platform never sends messages or DMs. |
| **Reports** | Market, province, category, platform, tier, collaborations, affinity, growth and campaigns. Filters by date, category, province, platform and brand. Exports to CSV, Excel and PDF (with Thai text), with an optional AI summary. |
| **AI** | OpenAI (`gpt-6-luna` by default) for summaries, evidence classification, outreach drafts, report narratives and proposals. It only receives stored facts, and every output is stored and labelled. With no key it runs in an offline facts-only mode. |
| **Installable app** | Works in every modern browser on phone, tablet and computer. Install it from the browser (Chrome/Edge/Android: *Install app*; iPhone/iPad: Share → *Add to Home Screen*). Bottom tab bar on phones, live search, offline screen. |
| **Instant scan** | *Scan now* on a creator updates followers and reads recent public posts (official YouTube / Instagram APIs) for brand tags, @mentions and #ad. Findings go to review, and the same scan runs daily. Following lists are never read, because no official API provides them. |
| **Admin** | Supabase logins, 5 roles, team invitations, plan/usage architecture (no payment provider connected), daily refresh & retention job, audit log. |
| **Creator portal (PDPA)** | Creators claim their profile with a bio code. They can then see their data, give or withdraw consent, download their data and delete their profile. |

---

## Folder structure

```
thai-creator-intel/
├── backend/                     Python API (FastAPI + SQLAlchemy)
│   ├── app/
│   │   ├── main.py              Starts the API, security headers, rate limiting
│   │   ├── config.py            All settings from environment variables
│   │   ├── models.py            29 database tables
│   │   ├── auth.py              Supabase login verification, roles, invitations
│   │   ├── services.py          Evidence rules, search, tiers
│   │   ├── affinity.py          Brand affinity engine (transparent scores)
│   │   ├── matching.py          Campaign matching engine
│   │   ├── research.py          Public web research (robots.txt, SSRF protection)
│   │   ├── ai.py                OpenAI integration + offline fallback
│   │   ├── exports.py           CSV / Excel / PDF (Thai font included)
│   │   ├── billing.py           Plans and usage limits
│   │   ├── providers/           mock, YouTube, Meta (Business Discovery), TikTok/Modash/HypeAuditor/Phyllo stubs
│   │   ├── routers/             API endpoints, one file per area
│   │   └── seed.py              Fictional demo data
│   ├── alembic/versions/        Migrations 0001–0003 (+ Row Level Security for Supabase)
│   └── tests/                   89 tests
├── frontend/                    Next.js 16 dashboard (TypeScript + Tailwind)
│   ├── app/                     19 pages (incl. /login, /submit, /privacy, /portal)
│   └── components/
└── docs/                        DEPLOYMENT · PROVIDERS · SECURITY · DATABASE
```

---

## Run it on your computer (about 15 minutes, once)

You need: **Python 3.11+** (on Windows tick "Add python.exe to PATH"), **Node.js 20+ LTS**, and **Git**.
A "terminal" is **PowerShell** on Windows (Windows key → type PowerShell) or **Terminal** on Mac.

### 1. Download the code
```
git clone https://github.com/khalil203/Digital-Marketing-Tools.git
cd Digital-Marketing-Tools/thai-creator-intel
```

### 2. Backend (terminal window #1)
**Windows**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
alembic upgrade head
python -m pytest
uvicorn app.main:app --reload
```
**Mac**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m pytest
uvicorn app.main:app --reload
```
You should see **89 passed**, then the API runs at http://localhost:8000 (API docs: http://localhost:8000/docs).
If PowerShell refuses to activate the venv, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 3. Dashboard (new terminal window #2)
```
cd Digital-Marketing-Tools/thai-creator-intel/frontend
npm install
copy .env.example .env.local      (Mac: cp .env.example .env.local)
npm run dev
```
Open **http://localhost:3000**. In local mode there is no login and you are automatically the Super Admin.

Stop either one with `Ctrl + C`. Next time: activate the venv + `uvicorn app.main:app --reload`, and `npm run dev`.

---

## Rules enforced in code (with tests)

- **Evidence or nothing.** Every relationship has a source URL, platform, excerpt, evidence type, confidence, verification status, permission status and provider.
- **Types can't be faked.** A mention can never become a collaboration or a follow. A follow needs consented or licensed data, because a following **count** is not a following **list**. A wishlist needs an explicit statement. Gifted, affiliate and event evidence can't be recorded as a paid partnership.
- **Human review.** Research findings, submissions and AI classifications stay pending until a person accepts them. "Confirmed" requires confidence ≥ 0.8.
- **Predictions are labelled and explained.** They are never mixed with observed relationships.
- **AI never invents data.** It only receives stored facts. Numbers in reports and proposals come from the database, and every output is stored with its model name.
- **Providers:** credentials + Super Admin approval are both required. Paid providers can't be approved until pricing, licensing, Thai coverage and follow-list availability are verified *with sources*.
- **Privacy:** business contacts only, each with a source. Nationality is stored only with a lawful source. Retention runs daily, consent can be withdrawn, and creators can export or delete their own data. Every change goes to the audit log.
- **No scraping:** no logins are bypassed, robots.txt is respected, social platforms are reached only through their official APIs, and no bulk DMs are sent.

See [`docs/SECURITY.md`](docs/SECURITY.md) for the full checklist.
