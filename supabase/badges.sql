-- TORCH badges (Dec 22 2026): each member's on-site badge counts (pages, songs, Bible chapters, visit days...),
-- so badges earned on one device show on their public profile. Run once in the Supabase SQL editor.
-- Counts never change a chart rank. Public can read; only the member can write their own row.
create table if not exists public.badge_counts (
  user_id uuid primary key references auth.users (id) on delete cascade,
  c jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  constraint badge_counts_size check (octet_length(c::text) < 60000)
);
alter table public.badge_counts enable row level security;
drop policy if exists "badges: read all" on public.badge_counts;
create policy "badges: read all" on public.badge_counts for select to anon, authenticated using (true);
drop policy if exists "badges: insert own" on public.badge_counts;
create policy "badges: insert own" on public.badge_counts for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "badges: update own" on public.badge_counts;
create policy "badges: update own" on public.badge_counts for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
grant select on public.badge_counts to anon, authenticated;
grant insert, update on public.badge_counts to authenticated;
