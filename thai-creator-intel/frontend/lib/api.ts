// Talks to the FastAPI backend. The address comes from NEXT_PUBLIC_API_URL.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

import { supabase } from "./supabase";

// Returns the Supabase Auth access token of the signed-in user (null in local dev mode).
async function getAccessToken(): Promise<string | null> {
  if (!supabase) return null;
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

export class ApiError extends Error {
  constructor(public status: number, public detail: unknown) {
    super(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map(errText).join(" ") : `Request failed (${status})`);
  }
}

function errText(d: unknown): string {
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && "msg" in d) {
    const o = d as { msg: string; loc?: unknown[] };
    return `${(o.loc || []).slice(1).join(".")}: ${o.msg}`;
  }
  return JSON.stringify(d);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getAccessToken();
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers || {}),
    },
    cache: "no-store",
  });
  if (res.status === 401 && supabase && typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
    window.location.href = "/login";
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, body?.detail ?? body);
  return body as T;
}

export function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

// ---------------------------------------------------------------- types (mirror backend/app/schemas.py)

export type RelType = "follows" | "collaborated" | "wishlist" | "mentioned";
export interface RelCounts { follows: number; collaborated: number; wishlist: number; mentioned: number; total: number }

export interface CreatorSummary {
  id: number; name: string; display_name: string | null; username: string | null; category: string | null;
  region: string | null; province: string | null; city: string | null; language: string | null;
  platforms: string[]; profile_picture_url: string | null; followers: number; engagement_rate: number | null;
  tier: string | null; relationship_counts: RelCounts; has_business_contact: boolean;
  last_verified_at: string | null; data_label: string;
  nationality: string | null; socials: SocialLink[];
}

export interface SocialLink { platform: string; username: string; url: string | null; followers: number | null }

export interface SocialAccount {
  id: number; platform: string; username: string; profile_url: string | null; profile_picture_url: string | null;
  follower_count: number | null; following_count: number | null; is_primary: boolean;
  last_synced_at: string | null; provider_source: string | null; data_label: string;
}

export interface Contact { id: number; contact_type: string; contact_value: string; source_url: string; verification_status: string; last_verified_at: string | null }

export interface Metric {
  id: number; social_account_id: number | null; followers: number | null; engagement_rate: number | null;
  average_views: number | null; average_likes: number | null; average_comments: number | null;
  posts_per_week: number | null; estimated_reach: number | null; recorded_at: string; data_source: string | null; data_label: string;
}

export interface CreatorDetail extends CreatorSummary {
  biography: string | null; district: string | null; nationality: string | null; nationality_source: string | null;
  social_accounts: SocialAccount[]; contacts: Contact[]; metrics: Metric[]; created_at: string; updated_at: string;
}

export interface Evidence {
  id: number; source_url: string; source_platform: string; evidence_type: string; evidence_excerpt: string;
  observed_at: string; verification_status: string; collection_method: string; permission_status: string; data_label: string;
}

export interface Relationship {
  id: number; creator_id: number; creator_name: string; brand_id: number; brand_name: string;
  relationship_type: RelType; collaboration_kind: string | null; confidence: number; verification_status: string;
  discovered_at: string; last_verified_at: string | null; provider_source: string; permission_status: string;
  notes: string | null; evidence: Evidence;
}

export interface BrandSummary { id: number; brand_name: string; category: string | null; industry: string | null; country: string | null; website: string | null; data_label: string; relationship_counts: RelCounts }
export interface BrandDetail extends BrandSummary {
  product_category: string | null; description: string | null; pr_agency: string | null;
  social_accounts: { id: number; platform: string; username: string; profile_url: string | null }[]; contacts: Contact[];
}

export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface Category { id: number; name: string; kind: string }
export interface Tier { tier: string; label: string; min: number; max: number | null }
export interface Province { en: string; th: string; region: string }

export interface Vocab {
  platforms: string[]; data_labels: string[]; relationship_types: RelType[]; verification_statuses: string[];
  collaboration_kinds: string[]; evidence_types: string[]; contact_types: string[]; permission_statuses: string[];
  allowed_evidence_for_relationship: Record<RelType, string[]>;
}

/** Download a file from the API (CSV, Excel, PDF) with the user's login token. */
export async function download(path: string, init: RequestInit = {}): Promise<void> {
  const token = await getAccessToken();
  const res = await fetch(`${API_URL}${path}`, { ...init, headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, body?.detail ?? `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const name = /filename=([^;]+)/.exec(res.headers.get("content-disposition") || "")?.[1] || "download";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}
