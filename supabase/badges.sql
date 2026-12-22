-- TORCH badges (Dec 22 2026): each member's on-site badge counts (pages, songs, Bible chapters, visit days...),
-- so badges earned on one device show on their public profile. Counts never change a chart rank.
-- Strictly additive: one new table, its policies and grants. Touches no existing table. Safe to run twice.
create table if not exists public.badge_counts (
  user_id uuid primary key references auth.users (id) on delete cascade,
  c jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  constraint badge_counts_size check (octet_length(c::text) < 60000)
);

alter table public.badge_counts enable row level security;

do $$
begin
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'badge_counts' and policyname = 'badges: read all') then
    create policy "badges: read all" on public.badge_counts
      for select to anon, authenticated using (true);
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'badge_counts' and policyname = 'badges: insert own') then
    create policy "badges: insert own" on public.badge_counts
      for insert to authenticated with check ((select auth.uid()) = user_id);
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'badge_counts' and policyname = 'badges: update own') then
    create policy "badges: update own" on public.badge_counts
      for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
  end if;
end $$;

grant select on public.badge_counts to anon, authenticated;
grant insert, update on public.badge_counts to authenticated;
