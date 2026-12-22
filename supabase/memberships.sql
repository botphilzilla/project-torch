-- TORCH memberships: Torchbearer (1), Pro (2), Team (3).
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run.
-- It only adds: six new tables and their functions. No DROP, and nothing that already exists is changed. Safe to run again.
-- The double vote for members is in member_votes.sql, for launch day, because it replaces a function the live site uses.
begin;

-- 1. Who pays for what. Only the Stripe webhook writes here (with the secret key); people can read their own row.
create table if not exists public.memberships (
  user_id              uuid primary key references auth.users(id) on delete cascade,
  tier                 smallint not null default 0 check (tier between 0 and 3),
  plan                 text not null default '',
  status               text not null default '',
  customer_id          text,
  subscription_id      text,
  current_period_end   timestamptz,
  cancel_at_period_end boolean not null default false,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now()
);
create index if not exists memberships_customer on public.memberships (customer_id);
alter table public.memberships enable row level security;
revoke all on public.memberships from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'memberships' and policyname = 'memberships: read own') then
  create policy "memberships: read own" on public.memberships for select to authenticated using (user_id = auth.uid());
end if; end $$;
grant select on public.memberships to authenticated;

-- 2. Team: the owner plus up to 4 more people by email, and the team's branding.
create table if not exists public.team_seats (
  owner      uuid not null default auth.uid() references auth.users(id) on delete cascade,
  email      text not null check (email = lower(email) and email ~ '^[^\s@]+@[^\s@]+\.[^\s@]+$' and length(email) <= 120),
  created_at timestamptz not null default now(),
  primary key (owner, email)
);
create index if not exists team_seats_email on public.team_seats (email);
create table if not exists public.team_settings (
  owner      uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  brand      jsonb not null default '{}' check (length(brand::text) <= 400000),
  digest     text not null default 'off' check (digest in ('off', 'week', 'month')),
  updated_at timestamptz not null default now()
);

-- A paid row counts while Stripe says it is live, plus 3 days of slack for a late card.
create or replace function public.paid_tier(uid uuid) returns int
language sql stable security definer set search_path = public as $$
  select coalesce((select m.tier::int from memberships m where m.user_id = uid and m.status in ('active', 'trialing', 'past_due')
    and (m.current_period_end is null or m.current_period_end > now() - interval '3 days')), 0)
$$;
revoke execute on function public.paid_tier(uuid) from public, anon, authenticated;

-- What someone can use: their own membership, or a seat on a live Team.
create or replace function public.member_tier(uid uuid, mail text) returns int
language sql stable security definer set search_path = public as $$
  select greatest(paid_tier(uid), case when coalesce(mail, '') <> '' and exists (
    select 1 from team_seats s where s.email = lower(mail) and paid_tier(s.owner) = 3) then 3 else 0 end)
$$;
revoke execute on function public.member_tier(uuid, text) from public, anon, authenticated;
grant execute on function public.member_tier(uuid, text) to service_role;

-- The same answer for the person who is signed in (used by the rules below).
create or replace function public.my_tier() returns int
language sql stable security definer set search_path = public as $$
  select member_tier(auth.uid(), (select u.email::text from auth.users u where u.id = auth.uid() and u.email_confirmed_at is not null))
$$;
revoke execute on function public.my_tier() from public, anon;
grant execute on function public.my_tier() to authenticated;
create or replace function public.owns_team() returns boolean
language sql stable security definer set search_path = public as $$ select paid_tier(auth.uid()) = 3 $$;
revoke execute on function public.owns_team() from public, anon;
grant execute on function public.owns_team() to authenticated;

create or replace function public.team_seat_cap() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  perform pg_advisory_xact_lock(hashtext(new.owner::text));
  if (select count(*) from team_seats where owner = new.owner) >= 4 then raise exception 'A Team has 5 seats'; end if;
  return new;
end $$;
create or replace trigger team_seat_cap before insert on public.team_seats for each row execute function public.team_seat_cap();

alter table public.team_seats enable row level security;
revoke all on public.team_seats from anon, authenticated;
alter table public.team_settings enable row level security;
revoke all on public.team_settings from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'team_seats' and policyname = 'seats: owner') then
  create policy "seats: owner" on public.team_seats for all to authenticated using (owner = auth.uid()) with check (owner = auth.uid() and owns_team());
end if; end $$;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'team_settings' and policyname = 'team: owner') then
  create policy "team: owner" on public.team_settings for all to authenticated using (owner = auth.uid()) with check (owner = auth.uid() and owns_team());
end if; end $$;
grant select, insert, delete on public.team_seats to authenticated;
grant select, insert, update, delete on public.team_settings to authenticated;

-- 3. Workspace: one row per member; people on a Team seat share the owner's row.
create table if not exists public.workspaces (
  owner      uuid primary key references auth.users(id) on delete cascade,
  data       jsonb not null default '{}' check (length(data::text) <= 400000),
  seen       jsonb not null default '{}',
  updated_at timestamptz not null default now()
);
alter table public.workspaces enable row level security;
revoke all on public.workspaces from anon, authenticated; -- no policies: only the two functions below and the server
create or replace function public.workspace_owner() returns uuid
language sql stable security definer set search_path = public as $$
  select case when paid_tier(auth.uid()) >= 2 then auth.uid() else (
    select s.owner from team_seats s join auth.users u on u.id = auth.uid() and u.email_confirmed_at is not null and s.email = lower(u.email)
    where paid_tier(s.owner) = 3 order by s.created_at limit 1) end
$$;
revoke execute on function public.workspace_owner() from public, anon, authenticated;
create or replace function public.workspace_get() returns jsonb
language sql stable security definer set search_path = public as $$ select data from workspaces where owner = workspace_owner() $$;
create or replace function public.workspace_put(d jsonb) returns void
language plpgsql security definer set search_path = public as $$
declare o uuid := workspace_owner();
begin
  if o is null then raise exception 'Pro or Team only'; end if;
  insert into workspaces (owner, data) values (o, d) on conflict (owner) do update set data = excluded.data, updated_at = now();
end $$;
revoke execute on function public.workspace_get(), public.workspace_put(jsonb) from public, anon;
grant execute on function public.workspace_get(), public.workspace_put(jsonb) to authenticated;

-- 4. Shared one-sheets. Made by functions/api/sheet; opening one adds 1 to views and stores nothing about the visitor.
create table if not exists public.onesheets (
  id         text primary key,
  owner      uuid not null references auth.users(id) on delete cascade,
  kind       text not null check (kind in ('onesheet', 'tour')),
  key        text not null,
  title      text not null default '',
  o          jsonb not null default '{}',
  b          jsonb,
  views      int not null default 0,
  created_at timestamptz not null default now()
);
create index if not exists onesheets_owner on public.onesheets (owner, created_at desc);
alter table public.onesheets enable row level security;
revoke all on public.onesheets from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'onesheets' and policyname = 'sheets: read own') then
  create policy "sheets: read own" on public.onesheets for select to authenticated using (owner = auth.uid());
end if; end $$;
grant select on public.onesheets to authenticated;
create or replace function public.sheet_open(sid text) returns table (kind text, key text, o jsonb, b jsonb)
language sql volatile security definer set search_path = public as $$
  update onesheets s set views = s.views + 1 where s.id = sid
    and member_tier(s.owner, (select u.email::text from auth.users u where u.id = s.owner)) >= 2
  returning s.kind, s.key, s.o, s.b
$$;
revoke execute on function public.sheet_open(text) from public, anon, authenticated;
grant execute on function public.sheet_open(text) to service_role;

-- 5. Profile theme, badge frame and the founding badge. Everyone can see them, only members can set them.
create table if not exists public.member_looks (
  user_id    uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  theme      text not null default 'none' check (theme ~ '^[a-z]{1,20}$'),
  frame      text not null default 'none' check (frame ~ '^[a-z]{1,20}$'),
  founder    boolean not null default true,
  updated_at timestamptz not null default now()
);
alter table public.member_looks enable row level security;
revoke all on public.member_looks from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'member_looks' and policyname = 'looks: public') then
  create policy "looks: public" on public.member_looks for select to anon, authenticated using (true);
end if; end $$;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'member_looks' and policyname = 'looks: members add') then
  create policy "looks: members add" on public.member_looks for insert to authenticated with check (user_id = auth.uid() and my_tier() >= 1);
end if; end $$;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'member_looks' and policyname = 'looks: members change') then
  create policy "looks: members change" on public.member_looks for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid() and my_tier() >= 1);
end if; end $$;
grant select on public.member_looks to anon, authenticated;
grant insert, update on public.member_looks to authenticated;

-- The server (checkout, webhook, one-sheets) works with the secret key.
grant select, insert, update, delete on public.memberships, public.team_seats, public.team_settings, public.workspaces, public.onesheets, public.member_looks to service_role;
commit;
