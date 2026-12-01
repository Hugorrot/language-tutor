-- Run in Supabase SQL Editor. No accounts are approved automatically.
-- Approval and revocation are controlled by an administrator in SQL Editor.
CREATE TABLE IF NOT EXISTS public.premium_memberships (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    approved_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz
);

-- This table must never be readable or writable with a browser key.
REVOKE ALL ON TABLE public.premium_memberships FROM anon, authenticated;
ALTER TABLE public.premium_memberships ENABLE ROW LEVEL SECURITY;

-- Example: after verifying the email in Authentication > Users, approve it:
-- INSERT INTO public.premium_memberships (user_id, status)
-- SELECT id, 'active' FROM auth.users WHERE lower(email) = lower('your-email@example.com')
-- ON CONFLICT (user_id) DO UPDATE SET status = 'active', expires_at = NULL, approved_at = now();
-- To revoke: UPDATE public.premium_memberships SET status = 'revoked' WHERE user_id = 'USER_UUID';
