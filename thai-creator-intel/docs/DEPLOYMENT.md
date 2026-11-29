# Deploying to the cloud (Phase 2)

Goal: database + logins on **Supabase**, API + dashboard on **Render**, code on **GitHub**.
Everything below can be done on the free tiers. Nothing here requires paying, except the Supabase project limit described in Step 1.

> Never paste passwords or keys into a chat, an issue or a commit. They go only into Render's
> environment-variable screens (or your local `.env`, which Git ignores).

---

## Step 1 — Supabase project (database + logins)

**Important:** Supabase's free plan allows **2 active projects**. Your account already has 2 active ones
(`shop-pos`, `second-brain`). Choose one option:

| Option | Cost | Notes |
|---|---|---|
| A. Pause a project you don't use right now (Supabase → project → Settings → General → Pause) | Free | Paused projects can be restored later. |
| B. Upgrade the organization to Pro | Paid monthly | Only if you need all projects running. |
| C. Use one of the existing projects | Free | **Not recommended** — mixes unrelated data and security settings. |

Then:
1. Supabase → **New project** → name `thai-creator-intel`, region **Southeast Asia (Singapore)**, choose a strong database password and save it in your password manager.
2. **Connect** button (top of the project) → **Session pooler** → copy the URI. This is your `DATABASE_URL` (replace `[YOUR-PASSWORD]`).
3. Project Settings → **API**: copy the **Project URL** (`SUPABASE_URL`) and the **anon / publishable** key (`NEXT_PUBLIC_SUPABASE_ANON_KEY` — this one is designed to be public).
4. Authentication → **Sign In / Providers**: keep **Email** on and **Confirm email** on.

The tables are created automatically by the API on its first start (`alembic upgrade head`), with Row Level Security on every table.

## Step 2 — Render (API + dashboard)

1. https://render.com → sign in with GitHub → **New → Blueprint** → choose `khalil203/Digital-Marketing-Tools`.
   Render reads `render.yaml` and proposes two free web services: **tci-api** and **tci-web**.
2. Fill in the values it asks for:

| Service | Variable | Value |
|---|---|---|
| tci-api | `DATABASE_URL` | Supabase session-pooler URI (Step 1.2) |
| tci-api | `SUPABASE_URL` | `https://<ref>.supabase.co` |
| tci-api | `BOOTSTRAP_ADMIN_EMAIL` | your email — your first sign-in becomes Super Admin |
| tci-api | `CORS_ORIGINS`, `PUBLIC_APP_URL` | `https://tci-web.onrender.com` (your dashboard address) |
| tci-api | `OPENAI_API_KEY`, `YOUTUBE_API_KEY`, `META_*` | leave empty for now (optional) |
| tci-web | `NEXT_PUBLIC_API_URL` | `https://tci-api.onrender.com` |
| tci-web | `NEXT_PUBLIC_SUPABASE_URL` | same as `SUPABASE_URL` |
| tci-web | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | anon / publishable key |

3. **Apply**. The first build takes a few minutes. Check that `https://tci-api.onrender.com/health` shows `"environment":"production","auth_mode":"supabase"`.
   The API **refuses to start** if production is configured unsafely (no real logins, or a SQLite database).
4. Supabase → Authentication → **URL Configuration**: Site URL = `https://tci-web.onrender.com`, and add the same address to Redirect URLs.

Free Render services sleep after ~15 minutes without visits; the first visit afterwards takes ~1 minute to wake up.

## Step 3 — First sign-in

1. Open the dashboard → **Create an account** with the `BOOTSTRAP_ADMIN_EMAIL` address → confirm the email → sign in. You are the Super Admin.
2. Settings → **Team** → invite teammates with a role. Anyone else who signs up gets a *creator* account that can only use the creator portal.
3. The database starts empty (mock data is never loaded in production). Add brands, creators and evidence, share `/submit` with creators, and connect providers (see `PROVIDERS.md`).

## Step 4 — Daily refresh & retention (free, via GitHub Actions)

GitHub repo → Settings → **Secrets and variables → Actions** → New repository secret:
- `TCI_API_URL` = `https://tci-api.onrender.com`
- `TCI_CRON_SECRET` = the value of `CRON_SECRET` shown on Render (tci-api → Environment)

The workflow `.github/workflows/daily-jobs.yml` then runs every night at 03:17 Bangkok time. You can also run it from the **Actions** tab.

## Backups

- Supabase free plan: daily backups are kept for a short period by Supabase. For your own copy, run regularly from your computer:
  `pg_dump "<DATABASE_URL>" -Fc -f tci-backup-YYYY-MM-DD.dump` (keep it encrypted, it contains personal data).
- Restore test: `pg_restore -d "<another database URL>" tci-backup-….dump` — try it once so you know it works.
- Upgrading to Supabase Pro adds point-in-time recovery.

## Before making the dashboard public — checklist

- [ ] `/health` shows `production` + `supabase`
- [ ] Signing in without an invitation leads only to the creator portal
- [ ] `https://tci-api.onrender.com/docs` returns 404 (API docs are off in production)
- [ ] Privacy notice: set `NEXT_PUBLIC_OPERATOR_NAME` and `NEXT_PUBLIC_PRIVACY_EMAIL` on tci-web, and have a Thai lawyer review `/privacy`
- [ ] GitHub repository visibility decided (it is currently **public**; code contains no secrets)
- [ ] Backup taken and restore tested once
