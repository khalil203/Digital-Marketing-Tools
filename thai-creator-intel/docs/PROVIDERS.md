# Data providers (Phase 3)

A provider is used only when **both** are true:
1. its credentials are set as environment variables (Render → tci-api → Environment, or local `.env`), and
2. a Super Admin approved it in **Data Providers** after reading its evaluation checklist.

Every checklist answer marked *verified* must carry a source link. Paid providers cannot be approved until
pricing, commercial-usage rights, contractual restrictions, Thailand coverage and follow-list availability
are all verified with sources — never on marketing claims alone.

## YouTube Data API v3 — official, free quota ✅ integrated
- What it gives: channel search (keyword, Thailand region), channel title, description, handle, country, subscriber count (unless hidden), views, video count. No minimum size.
- Setup: https://console.cloud.google.com → new project → APIs & Services → Library → **YouTube Data API v3** → Enable → Credentials → **Create API key** → restrict it to the YouTube Data API → put it in `YOUTUBE_API_KEY` → Data Providers → *Approve after review*.
- Cost: free within the daily quota (keyword searches use much more quota than channel look-ups).
- Before go-live, read the YouTube API Developer Policies on how long stored data may be kept. The daily job re-syncs YouTube accounts weekly.

## Meta / Instagram Graph API — Business Discovery ✅ integrated
- What it gives: for an Instagram **professional** account whose **exact username** you know: followers, follows **count**, media count, bio, website, recent posts' likes/comments (used to estimate engagement).
- What it does **not** give: keyword or location search, personal accounts, or the **list** of accounts someone follows.
- Setup (one-time, needs your own Instagram professional account linked to a Facebook Page):
  1. https://developers.facebook.com → My Apps → Create app (Business).
  2. Add the Instagram product; connect your professional account.
  3. Get a long-lived access token with `instagram_basic` and `pages_show_list`.
  4. Find your Instagram user ID (`/me/accounts` → page → `instagram_business_account`).
  5. Set `META_IG_USER_ID` and `META_ACCESS_TOKEN`, then approve in Data Providers.
- Tokens expire — renew before expiry.

## TikTok — evaluation needed ⏸
Official access is restricted (research access for eligible organisations, or creator-authorised login).
No scraping. Evaluate eligibility and terms first; until then, use the creator submission form and manual evidence.

## Modash, HypeAuditor, Phyllo — paid, evaluation needed ⏸
Placeholders exist so they can be plugged in without changing the rest of the platform. For each, record from
official documentation and the contract: endpoints, fields, whether following lists exist, public vs consented
data, Thailand coverage, minimum follower threshold, refresh frequency, commercial-use rights, retention rules,
rate limits, pricing and restrictions. Ask for a trial key; do not subscribe before the checklist is complete.

## Creator submission form — free ✅
Share `https://<your-dashboard>/submit`. Creators of any size submit their profile with consent; you review
them in Brand Intelligence → Creator submissions. This is the main route for nano and local creators.

## Adding a new provider (for developers)
Create a class in `backend/app/providers/` implementing `CreatorDataProvider` (`is_configured`,
`search_creators`, `get_profile`, `evaluation`) and add it to `registry.py`. Nothing else changes.
