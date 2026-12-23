-- TORCH launch hardening. Run ON LAUNCH DAY, after data/launch.json is set to public and that deploy is live.
-- Before then it would break the private beta: part 3 turns off the tester log and the NDA check.
-- Safe to run again. Deletes no data.

-- 1. Forms: anyone can send one without signing in, so cap how fast rows can arrive (a script could fill the database).
create index if not exists submissions_created on public.submissions (created_at);
create or replace function public.submissions_limit() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if (select count(*) from public.submissions where created_at > now() - interval '1 minute') >= 30
     or (new.email is not null and
         (select count(*) from public.submissions where created_at > now() - interval '1 hour' and lower(email) = lower(new.email)) >= 20) then
    raise exception 'Too many messages right now. Please try again in a few minutes.';
  end if;
  return new;
end $$;
revoke execute on function public.submissions_limit() from public, anon, authenticated;
drop trigger if exists submissions_limit on public.submissions;
create trigger submissions_limit before insert on public.submissions for each row execute function public.submissions_limit();

-- 2. Newsletter sign-ups without an account: the same idea.
create index if not exists newsletter_created on public.newsletter (created_at);
create or replace function public.newsletter_limit() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.source = 'form' and (select count(*) from public.newsletter where source = 'form' and created_at > now() - interval '1 minute') >= 60 then
    raise exception 'Too many sign-ups right now. Please try again in a few minutes.';
  end if;
  return new;
end $$;
revoke execute on function public.newsletter_limit() from public, anon, authenticated;
drop trigger if exists newsletter_limit on public.newsletter;
create trigger newsletter_limit before insert on public.newsletter for each row execute function public.newsletter_limit();

-- 3. Beta-only functions that anyone could call: writing fake page views, and asking whether an email signed the NDA.
revoke execute on function public.beta_seen(text, text, text) from anon, authenticated;
revoke execute on function public.beta_nda_signed(text) from anon, authenticated;
do $$ begin
  if to_regprocedure('public.beta_ping(text,text,text)') is not null then
    execute 'revoke execute on function public.beta_ping(text, text, text) from anon, authenticated'; end if;
  if to_regprocedure('public.beta_check(text)') is not null then
    execute 'revoke execute on function public.beta_check(text) from anon, authenticated'; end if;
end $$;

-- 4. Feedback screenshots: only signed-in members can upload (visitors could fill the storage). Text feedback still works for everyone.
drop policy if exists "feedback screenshots: anyone can upload" on storage.objects;
drop policy if exists "feedback screenshots: members can upload" on storage.objects;
create policy "feedback screenshots: members can upload" on storage.objects
  for insert to authenticated with check (bucket_id = 'feedback');

-- 5. Reviews follow the same no links, emails or phone numbers rule as testimonies (older reviews are left alone).
alter table public.reviews drop constraint if exists reviews_no_contact;
alter table public.reviews add constraint reviews_no_contact check (body is null or public.torch_no_contact(body)) not valid;

notify pgrst, 'reload schema';
