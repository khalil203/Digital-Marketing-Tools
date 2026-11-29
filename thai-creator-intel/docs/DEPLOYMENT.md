# Deploying to the cloud (Phase 2)

Goal: database + logins on **Supabase**, API + dashboard on **Render**, code on **GitHub**.
Everything below can be done on the free tiers. Nothing here requires paying, except the Supabase project limit described in Step 1.

> Never paste passwords or keys into a chat, an issue or a commit. They go only into Render's
> environment-variable screens (or your local `.env`, which Git ignores).

---

## Step 1 — Supabase project ✅ done

- Project **thai-creator-intel** · ref `kzqingbdibpviartdzqn` · Singapore · free plan
  (created 29 Nov 2026; the `second-brain` project was paused to free the slot — unpause it from the Supabase dashboard when needed, after pausing another project).
- All 30 tables created at migration version `0003`, Row Level Security on every table. Supabase's advisor
  only reports "RLS enabled, no policy" — intended: the public API can read nothing; everything goes through the backend.
- Logins are signed with **ES256** public keys, so the API needs only `SUPABASE_URL` (already in `render.yaml`) — no JWT secret.
- `SUPABASE_URL` and the publishable key are already filled into `render.yaml`.

**Your part (2 minutes):**
1. Supabase → project **thai-creator-intel** → Project Settings → **Database** → **Reset database password**. Save it in your password manager.
2. **Connect** button (top bar) → **Session pooler** → copy the URI and replace `[YOUR-PASSWORD]`. That is your `DATABASE_URL` for Render. Don't share it anywhere else.

## Step 2 — Render (API + dashboard)

1. https://render.com → sign in with GitHub → **New → Blueprint** → choose `khalil203/Digital-Marketing-Tools`.
   Render reads `render.yaml` and proposes two free web services: **tci-api** and **tci-web**. Supabase values are pre-filled.
2. Fill in the values it asks for:

| Service | Variable | Value |
|---|---|---|
| tci-api | `DATABASE_URL` | Supabase session-pooler URI (Step 1.2) |
| tci-api | `BOOTSTRAP_ADMIN_EMAIL` | your email — your first sign-in becomes Super Admin |
| tci-api | `CORS_ORIGINS`, `PUBLIC_APP_URL` | `https://tci-web.onrender.com` (your dashboard address) |
| tci-api | `OPENAI_API_KEY`, `YOUTUBE_API_KEY`, `META_*` | leave empty for now (optional) |
| tci-web | `NEXT_PUBLIC_API_URL` | `https://tci-api.onrender.com` |

3. **Apply**. The first build takes a few minutes. Check that `https://tci-api.onrender.com/health` shows `"environment":"production","auth_mode":"supabase"`.
   The API **refuses to start** if production is configured unsafely (no real logins, or a SQLite database).
4. Supabase → Authentication → **URL Configuration**: Site URL = `https://tci-web.onrender.com`, and add the same address to Redirect URLs.

Free Render services sleep after ~15 minutes without visits; the first visit afterwards takes ~1 minute to wake up.

## Step 3 — First sign-in

1. Open the dashboard → **Create an account** with the `BOOTSTRAP_ADMIN_EMAIL` address → confirm the email → sign in. You are the Super Admin.
2. Settings → **Team** → invite teammates with a role. Anyone else who signs up gets a *creator* account that can only use the creator portal.
3. The database starts empty (mock data is never loaded in production). Add brands, creators and evidence, share `/submit` with creators, and connect providers (see `PROVIDERS.md`).

## Google sign-in

The login page has **Continue with Google**. It works once Google is switched on in Supabase:
1. Google Cloud Console → APIs & Services → **OAuth consent screen** (External, app name, your email) → then **Credentials → Create credentials → OAuth client ID → Web application**.
2. Authorized JavaScript origins: `https://tci-web-miy8.onrender.com`
   Authorized redirect URIs: `https://kzqingbdibpviartdzqn.supabase.co/auth/v1/callback`
3. Copy the **Client ID** and **Client secret** → Supabase → Authentication → **Sign In / Providers → Google** → enable, paste both, Save.
4. Supabase → Authentication → **URL Configuration**: Site URL `https://tci-web-miy8.onrender.com`, Redirect URL `https://tci-web-miy8.onrender.com/**`.

Signing in with Google using `BOOTSTRAP_ADMIN_EMAIL` makes that account the Super Admin.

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
