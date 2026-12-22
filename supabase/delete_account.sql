-- Delete my account (Philip, Dec 22): the "Delete my account" button in My TORCH settings calls this.
-- It only ever deletes the signed-in person's own account (auth.uid()); nobody can delete someone else's.
-- Deleting the auth.users row removes everything tied to it through "on delete cascade": profile, follows,
-- votes, reviews, testimonies, game scores, badges, claims, memberships and Team tables.
-- Also removed here: the newsletter row and Team seats other owners gave this email.
-- Founding numbers are never reused: the person's number is kept in founding_retired, and new numbers
-- start above both member_badges and founding_retired.
-- Photos in the avatars bucket are removed by the site first (storage rows can't be deleted from SQL).
-- No DROP statements. Safe to run more than once.

-- 1. Retired founding numbers (nobody can read or change these from the site).
create table if not exists public.founding_retired (
  founding_no int primary key,
  retired_at  timestamptz not null default now()
);
alter table public.founding_retired enable row level security;
revoke all on public.founding_retired from anon, authenticated;

-- 2. New founding numbers skip retired ones (same as before, plus founding_retired).
create or replace function public.member_badge_issue() returns trigger
language plpgsql security definer set search_path = public as $$
declare was boolean := false; paid boolean := new.tier >= 1 and new.status in ('active', 'past_due');
begin
  if tg_op = 'UPDATE' then was := old.tier >= 1 and old.status in ('active', 'past_due'); end if;
  if paid and not was then
    perform pg_advisory_xact_lock(hashtext('founding_no'));
    insert into member_badges (user_id, founding_no, streak_start)
      values (new.user_id, greatest((select max(founding_no) from member_badges), (select max(founding_no) from founding_retired), 0) + 1, now())
      on conflict (user_id) do update set streak_start = now();
  elsif was and not paid then
    update member_badges set streak_start = null where user_id = new.user_id;
  end if;
  return new;
end $$;
revoke execute on function public.member_badge_issue() from public, anon, authenticated;

-- 3. The button.
create or replace function public.delete_my_account()
returns void
language plpgsql
security definer
set search_path = public, auth
as $$
declare
  uid uuid := auth.uid();
  em  text;
begin
  if uid is null then
    raise exception 'not signed in';
  end if;
  -- A membership that can still renew at Stripe must be canceled first.
  if exists (select 1 from memberships where user_id = uid and subscription_id is not null
             and cancel_at_period_end = false and status not in ('canceled', 'incomplete_expired')) then
    raise exception 'active subscription: cancel your membership first';
  end if;
  select lower(email) into em from auth.users where id = uid;
  perform pg_advisory_xact_lock(hashtext('founding_no'));
  insert into founding_retired (founding_no)
    select founding_no from member_badges where user_id = uid and founding_no is not null
    on conflict do nothing;
  delete from newsletter where user_id = uid or (em is not null and lower(email) = em);
  if em is not null then
    delete from team_seats where email = em;
  end if;
  delete from auth.users where id = uid;
end;
$$;

revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
