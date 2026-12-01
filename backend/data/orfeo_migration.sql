-- Apply once in Supabase SQL Editor before running the integrated backend.
-- Adds Orfeo's two-clean-session mistake tracking to the existing hosted database.
ALTER TABLE public.errors
    ADD COLUMN IF NOT EXISTS clean_sessions INTEGER NOT NULL DEFAULT 0;
