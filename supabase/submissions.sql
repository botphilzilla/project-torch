-- Torch: backup copy of every form submission (Submit, Contact, Promote, Events, beta feedback).
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run again.
-- Visitors can only ADD rows. Nobody can read them from the site; you read them in Table Editor > submissions.

create table if not exists public.submissions (
  id          bigint generated always as identity primary key,
  kind        text not null check (length(kind) between 1 and 200),
  email       text check (email is null or length(email) <= 200),
  data        jsonb not null check (pg_column_size(data) <= 60000),
  page        text check (page is null or length(page) <= 300),
  status      text not null default 'new' check (status in ('new','done','spam')),
  created_at  timestamptz not null default now()
);
alter table public.submissions enable row level security;

drop policy if exists "submissions: anyone can add" on public.submissions;
create policy "submissions: anyone can add" on public.submissions
  for insert to anon, authenticated
  with check (status = 'new');
-- No select/update/delete policies: only you (in the Table Editor) can read or change them.

grant insert on public.submissions to anon, authenticated;
