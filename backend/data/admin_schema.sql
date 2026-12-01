-- Run in Supabase SQL Editor after premium_schema.sql.
-- Insert an exact Auth user UUID below to designate the platform administrator.
-- An administrator can approve or deny accounts in the app, but cannot grant admin roles.
CREATE TABLE IF NOT EXISTS public.platform_admins (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now()
);

REVOKE ALL ON TABLE public.platform_admins FROM anon, authenticated;
ALTER TABLE public.platform_admins ENABLE ROW LEVEL SECURITY;

-- After verifying the account in Authentication > Users:
-- INSERT INTO public.platform_admins (user_id) VALUES ('USER_UUID')
-- ON CONFLICT (user_id) DO NOTHING;
