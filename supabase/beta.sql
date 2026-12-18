-- Torch private beta: invite codes, NDA sign-offs and in-site feedback screenshots.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run again.
-- Run supabase/submissions.sql first (NDA sign-offs and feedback are saved there).

-- 1. Invite codes. Add one row per tester in Table Editor > beta_invites (code + their name).
--    Set active = false to shut a tester out.
create table if not exists public.beta_invites (
  code        text primary key check (code ~ '^[A-Za-z0-9-]{4,40}$'),
  name        text,
  email       text,
  active      boolean not null default true,
  created_at  timestamptz not null default now()
);
alter table public.beta_invites enable row level security;
-- No policies: the site can't list codes. It can only ask "is this code valid?" below.

create or replace function public.beta_check(c text)
returns boolean language sql security definer set search_path = public stable as $$
  select exists (select 1 from public.beta_invites where upper(code) = upper(trim(c)) and active);
$$;
revoke all on function public.beta_check(text) from public;
grant execute on function public.beta_check(text) to anon, authenticated;

-- A starter code you can hand out right away (change or deactivate it any time).
insert into public.beta_invites (code, name) values ('TORCH-BETA', 'Shared starter code')
  on conflict (code) do nothing;

-- 2. Screenshot uploads from the Feedback button (images only, up to 5 MB, nobody can list or read them from the site).
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
  values ('feedback', 'feedback', false, 5242880, array['image/png','image/jpeg','image/webp','image/gif'])
  on conflict (id) do nothing;

drop policy if exists "feedback screenshots: anyone can upload" on storage.objects;
create policy "feedback screenshots: anyone can upload" on storage.objects
  for insert to anon, authenticated
  with check (bucket_id = 'feedback');
