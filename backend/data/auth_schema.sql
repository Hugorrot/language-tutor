-- Run once in Supabase SQL Editor after postgres_schema.sql.
-- Existing unsigned local learners remain unclaimed and invisible to signed-in users.
ALTER TABLE public.learners ADD COLUMN IF NOT EXISTS owner_id uuid REFERENCES auth.users(id);
CREATE INDEX IF NOT EXISTS idx_learners_owner ON public.learners(owner_id);

-- The browser's publishable key must not access application tables directly.
-- The backend connects as the table owner through DATABASE_URL and enforces
-- ownership after verifying the Supabase access token. No anon/authenticated
-- policies are created for these tables.
REVOKE ALL ON TABLE public.learners, public.learner_levels, public.sessions,
    public.messages, public.errors, public.cards, public.reviews,
    public.tutor_vectors FROM anon, authenticated;
ALTER TABLE public.learners ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learner_levels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.errors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tutor_vectors ENABLE ROW LEVEL SECURITY;
