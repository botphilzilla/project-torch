-- TORCH: Torchbearer accounts (fans), follows/favorites, song votes and the weekly newsletter list.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run.
-- Safe to run again: it only creates what is missing and replaces functions/policies.
-- Votes never change chart ranks. Charts come only from the nightly build.

-- 0. The weekly cutoff: Thursday 9 PM Central. torch_week() is the date of the NEXT cutoff,
--    so every prediction made this week is filed under the Thursday it locks on.
create or replace function public.torch_week() returns date
language sql stable as $$
  with s as (select (now() at time zone 'America/Chicago') - interval '21 hours' as t)
  select (t::date + (case when ((4 - extract(isodow from t)::int + 7) % 7) = 0 then 7
                          else ((4 - extract(isodow from t)::int + 7) % 7) end))::date
  from s
$$;
grant execute on function public.torch_week() to anon, authenticated;

-- 1. Torchbearers: a public display name per account (nothing else is public).
create table if not exists public.torchbearers (
  user_id    uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  name       text not null check (name ~ '^[A-Za-z0-9 ._-]{2,24}$'),
  created_at timestamptz not null default now()
);
create unique index if not exists torchbearers_name_uq on public.torchbearers (lower(name));
alter table public.torchbearers enable row level security;
drop policy if exists "tb: public names" on public.torchbearers;
create policy "tb: public names" on public.torchbearers for select to anon, authenticated using (true);
drop policy if exists "tb: insert own" on public.torchbearers;
create policy "tb: insert own" on public.torchbearers for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "tb: update own" on public.torchbearers;
create policy "tb: update own" on public.torchbearers for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

-- 2. Follows: artists, labels, producers, outlets/creators/churches, hymns; and saved songs. Private to the owner.
create table if not exists public.follows (
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  kind       text not null check (kind in ('artist','song','label','producer','outlet','hymn')),
  key        text not null check (length(key) between 1 and 120),
  created_at timestamptz not null default now(),
  primary key (user_id, kind, key)
);
alter table public.follows enable row level security;
drop policy if exists "follows: own" on public.follows;
create policy "follows: own" on public.follows for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());

-- 3. Song votes: one up or down per person per song. Totals are public, who voted is not.
create table if not exists public.song_votes (
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  song_id    text not null check (song_id ~ '^[A-Za-z0-9_:-]{6,120}$'),
  v          smallint not null check (v in (-1, 1)),
  updated_at timestamptz not null default now(),
  primary key (user_id, song_id)
);
alter table public.song_votes enable row level security;
drop policy if exists "votes: own" on public.song_votes;
create policy "votes: own" on public.song_votes for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());

create or replace function public.song_vote_counts(ids text[])
returns table (song_id text, up bigint, down bigint)
language sql stable security definer set search_path = public as $$
  select song_id, count(*) filter (where v = 1), count(*) filter (where v = -1)
  from public.song_votes where song_id = any(ids[1:200]) group by song_id
$$;
grant execute on function public.song_vote_counts(text[]) to anon, authenticated;

-- 4. Newsletter: every new TORCH account (fan or artist) is signed up automatically.
--    People can also sign up with just an email (no account), and anyone can unsubscribe.
create table if not exists public.newsletter (
  email        text primary key check (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' and length(email) <= 200),
  user_id      uuid references auth.users(id) on delete set null,
  subscribed   boolean not null default true,
  source       text not null default 'signup' check (source in ('signup','form')),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
alter table public.newsletter enable row level security;
-- Anyone can add an email from the site form. Nobody can read the list from the site.
drop policy if exists "nl: insert from form" on public.newsletter;
create policy "nl: insert from form" on public.newsletter for insert to anon, authenticated
  with check (subscribed = true and source = 'form' and user_id is null);
-- Signed-in people can see and change only their own row.
drop policy if exists "nl: read own" on public.newsletter;
create policy "nl: read own" on public.newsletter for select to authenticated using (user_id = auth.uid());
drop policy if exists "nl: update own" on public.newsletter;
create policy "nl: update own" on public.newsletter for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

-- New account -> on the list (or linked, if the email was already on it from the form).
create or replace function public.newsletter_on_signup() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.email is not null then
    insert into public.newsletter (email, user_id, source) values (lower(new.email), new.id, 'signup')
    on conflict (email) do update set user_id = excluded.user_id, updated_at = now();
  end if;
  return new;
end $$;
drop trigger if exists newsletter_on_signup on auth.users;
create trigger newsletter_on_signup after insert on auth.users for each row execute function public.newsletter_on_signup();

-- People who already have an account join the list now.
insert into public.newsletter (email, user_id, source)
  select lower(email), id, 'signup' from auth.users where email is not null
on conflict (email) do nothing;

-- One-click unsubscribe from an email link, no sign-in needed (the link carries a private token).
alter table public.newsletter add column if not exists token uuid not null default gen_random_uuid();
create or replace function public.newsletter_unsubscribe(t uuid) returns boolean
language sql security definer set search_path = public as $$
  update public.newsletter set subscribed = false, updated_at = now() where token = t returning true
$$;
grant execute on function public.newsletter_unsubscribe(uuid) to anon, authenticated;

-- 5. Public profiles. Everything in torchbearers is public, so only what people choose to show is saved:
--    real_name stays empty unless they want it shown.
alter table public.torchbearers add column if not exists real_name text check (real_name is null or length(real_name) <= 60);
alter table public.torchbearers add column if not exists avatar    text check (avatar is null or avatar ~ '^https://mdulvyiuzsvqwkppacwy\.supabase\.co/storage/v1/object/public/avatars/');
alter table public.torchbearers add column if not exists bio       text check (bio is null or length(bio) <= 300);
alter table public.torchbearers add column if not exists website   text check (website is null or (website ~ '^https://' and length(website) <= 200));
alter table public.torchbearers add column if not exists instagram text check (instagram is null or instagram ~ '^[A-Za-z0-9._]{1,30}$');
alter table public.torchbearers add column if not exists tiktok    text check (tiktok is null or tiktok ~ '^[A-Za-z0-9._]{1,30}$');
alter table public.torchbearers add column if not exists x         text check (x is null or x ~ '^[A-Za-z0-9_]{1,15}$');
alter table public.torchbearers add column if not exists youtube   text check (youtube is null or youtube ~ '^@?[A-Za-z0-9._-]{1,60}$');
alter table public.torchbearers add column if not exists alerts    boolean not null default true; -- email alerts for what they follow

-- Profile photos: public bucket, each person can only write inside their own folder (their user id).
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('avatars', 'avatars', true, 2097152, array['image/jpeg','image/png','image/webp'])
on conflict (id) do nothing;
drop policy if exists "avatars: own folder insert" on storage.objects;
create policy "avatars: own folder insert" on storage.objects for insert to authenticated
  with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);
drop policy if exists "avatars: own folder update" on storage.objects;
create policy "avatars: own folder update" on storage.objects for update to authenticated
  using (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);
drop policy if exists "avatars: own folder delete" on storage.objects;
create policy "avatars: own folder delete" on storage.objects for delete to authenticated
  using (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);

-- 6. Song reviews, rated out of 10. Public. They never change the charts.
--    To hide a review: Table Editor > reviews > set hidden = true.
create table if not exists public.reviews (
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  song_id    text not null check (song_id ~ '^[A-Za-z0-9_:-]{6,120}$'),
  artist_key text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  rating     smallint not null check (rating between 1 and 10),
  body       text check (body is null or length(body) <= 1500),
  hidden     boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (user_id, song_id)
);
alter table public.reviews enable row level security;
drop policy if exists "reviews: public" on public.reviews;
create policy "reviews: public" on public.reviews for select to anon, authenticated using (not hidden or user_id = auth.uid());
drop policy if exists "reviews: insert own" on public.reviews;
create policy "reviews: insert own" on public.reviews for insert to authenticated with check (user_id = auth.uid() and not hidden);
drop policy if exists "reviews: update own" on public.reviews;
create policy "reviews: update own" on public.reviews for update to authenticated using (user_id = auth.uid() and not hidden) with check (user_id = auth.uid() and not hidden);
drop policy if exists "reviews: delete own" on public.reviews;
create policy "reviews: delete own" on public.reviews for delete to authenticated using (user_id = auth.uid());
create index if not exists reviews_song on public.reviews (song_id);

-- Public numbers for a profile (counts only; what someone follows stays private).
create or replace function public.tb_stats(uid uuid)
returns table (follows bigint, saved bigint, reviews bigint, votes bigint)
language sql stable security definer set search_path = public as $$
  select (select count(*) from public.follows where user_id = uid and kind <> 'song'),
         (select count(*) from public.follows where user_id = uid and kind = 'song'),
         (select count(*) from public.reviews where user_id = uid and not hidden),
         (select count(*) from public.song_votes where user_id = uid)
$$;
grant execute on function public.tb_stats(uuid) to anon, authenticated;
