// Supabase Auth client. Only active when both public values are set (Phase 2 / production).
// The anon/publishable key is designed to be public; Row Level Security keeps the database closed.
import { createClient, type SupabaseClient } from "@supabase/supabase-js";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL || "";
const key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "";

export const authEnabled = Boolean(url && key);
export const supabase: SupabaseClient | null = authEnabled ? createClient(url, key) : null;
