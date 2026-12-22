-- Who can see and change what in Songwriter Studio. Runs on a throwaway Postgres (never the live one), after a stub of auth.users and
-- auth.uid(), supabase/memberships.sql, 2026_12_memberships_and_team_api.sql and 2026_12_songwriter_studio.sql. Any failure stops it.
\set ON_ERROR_STOP 1
insert into auth.users (id, email) values ('00000000-0000-0000-0000-00000000000a', 'pro@x.co'), ('00000000-0000-0000-0000-00000000000b', 'pro2@x.co'), ('00000000-0000-0000-0000-00000000000c', 'fan@x.co'),
  ('00000000-0000-0000-0000-00000000000d', 'boss@x.co'), ('00000000-0000-0000-0000-00000000000e', 'seat@x.co'), ('00000000-0000-0000-0000-00000000000f', 'boss2@x.co');
insert into memberships (user_id, tier, status) values ('00000000-0000-0000-0000-00000000000a', 2, 'active'), ('00000000-0000-0000-0000-00000000000b', 2, 'active'), ('00000000-0000-0000-0000-00000000000c', 1, 'active'),
  ('00000000-0000-0000-0000-00000000000d', 3, 'active'), ('00000000-0000-0000-0000-00000000000f', 3, 'active');
insert into team_seats (owner, email) values ('00000000-0000-0000-0000-00000000000d', 'seat@x.co');
create schema if not exists tst;
create or replace function tst.is(name text, got anyelement, want anyelement) returns void language plpgsql as $$ begin if got is distinct from want then raise exception 'FAIL %: got %, wanted %', name, got, want; end if; raise notice 'ok %', name; end $$;
create or replace function tst.no(name text, q text) returns void language plpgsql as $$ declare n int; begin
  begin execute q; get diagnostics n = row_count; exception when others then raise notice 'ok % (%)', name, sqlerrm; return; end;
  if n > 0 then raise exception 'FAIL %: it was allowed', name; end if; raise notice 'ok % (0 rows)', name; end $$;
grant usage on schema tst to public;

set role authenticated;
set app.uid = '00000000-0000-0000-0000-00000000000a';
insert into songwriter_drafts (title, lyrics) values ('A1', 'one');
insert into songwriter_drafts (title, lyrics, parent_draft_id) select 'A1', 'two', id from songwriter_drafts;
select tst.is('version comes from the parent', (select max(version) from songwriter_drafts), 2);
select tst.no('cannot write as someone else', $$insert into songwriter_drafts (title, user_id) values ('x', '00000000-0000-0000-0000-00000000000b')$$);
select tst.no('cannot set the version', $$insert into songwriter_drafts (title, version) values ('x', 9)$$);
select tst.no('Pro cannot use a Team folder', $$insert into songwriter_drafts (title, team_id) values ('x', '00000000-0000-0000-0000-00000000000d')$$);
select tst.no('cannot write a review', $$insert into songwriter_reviews (draft_id, user_id, score_hook, score_originality, score_singability) select id, user_id, 99, 99, 99 from songwriter_drafts limit 1$$);
select tst.no('cannot reset the count', $$insert into songwriter_usage values ('00000000-0000-0000-0000-00000000000a', '2026-12', 0)$$);
select tst.no('cannot call the quota functions', $$select studio_take('00000000-0000-0000-0000-00000000000a', '')$$);
select tst.is('Pro reads the challenge', (select count(*) from weekly_gap_challenges), 6::bigint);
set app.uid = '00000000-0000-0000-0000-00000000000b';
select tst.is('another Pro sees none of it', (select count(*) from songwriter_drafts), 0::bigint);
select tst.no('another Pro cannot change it', $$update songwriter_drafts set title = 'mine'$$);
select tst.no('another Pro cannot delete it', $$delete from songwriter_drafts$$);
reset role; create temp table ids as select id from songwriter_drafts where version = 1; grant select on ids to public; set role authenticated;
select tst.no('cannot build on a stranger''s draft', $$insert into songwriter_drafts (title, parent_draft_id) select 'x', id from ids$$);
set app.uid = '00000000-0000-0000-0000-00000000000c';
select tst.no('Torchbearer cannot save a draft', $$insert into songwriter_drafts (title) values ('x')$$);
select tst.is('Torchbearer cannot read the challenge', (select count(*) from weekly_gap_challenges), 0::bigint);
-- Team folder: private until the writer moves it in, then readable, never changeable, by that Team only
set app.uid = '00000000-0000-0000-0000-00000000000e';
insert into songwriter_drafts (title, lyrics) values ('T1', 'x');
set app.uid = '00000000-0000-0000-0000-00000000000d';
select tst.is('private from the Team owner', (select count(*) from songwriter_drafts), 0::bigint);
set app.uid = '00000000-0000-0000-0000-00000000000e';
select tst.no('not into another Team', $$update songwriter_drafts set team_id = '00000000-0000-0000-0000-00000000000f'$$);
update songwriter_drafts set team_id = '00000000-0000-0000-0000-00000000000d';
select tst.is('moving it is not an edit', (select updated_at = created_at from songwriter_drafts), true);
set app.uid = '00000000-0000-0000-0000-00000000000d';
select tst.is('the Team reads it', (select count(*) from songwriter_drafts), 1::bigint);
select tst.no('the Team cannot change it', $$update songwriter_drafts set lyrics = 'y'$$);
select tst.no('the Team cannot delete it', $$delete from songwriter_drafts$$);
insert into songwriter_drafts (title, parent_draft_id) select 'my take', id from songwriter_drafts;
set app.uid = '00000000-0000-0000-0000-00000000000f';
select tst.is('another Team sees nothing', (select count(*) from songwriter_drafts), 0::bigint);
set role anon; set app.uid = '';
select tst.no('visitors: drafts', 'select 1 from songwriter_drafts'); select tst.no('visitors: reviews', 'select 1 from songwriter_reviews'); select tst.no('visitors: usage', 'select 1 from songwriter_usage'); select tst.no('visitors: challenge', 'select 1 from weekly_gap_challenges');
-- Limits
set role service_role;
select tst.is('Pro gets 25', (select count(studio_take('00000000-0000-0000-0000-00000000000a', 'pro@x.co')) from generate_series(1, 30)), 25::bigint);
select studio_give_back('00000000-0000-0000-0000-00000000000a', 'pro@x.co', studio_month());
select tst.is('one given back', (select used from studio_quota('00000000-0000-0000-0000-00000000000a', 'pro@x.co')), 24);
select tst.is('a Team shares 100', (select count(studio_take(case when n % 2 = 0 then '00000000-0000-0000-0000-00000000000d' else '00000000-0000-0000-0000-00000000000e' end::uuid, case when n % 2 = 0 then 'boss@x.co' else 'seat@x.co' end)) from generate_series(1, 120) n), 100::bigint);
select tst.is('Torchbearer gets none', studio_take('00000000-0000-0000-0000-00000000000c', 'fan@x.co'), null::text);
select tst.is('the reviewer can open a Team draft', (select count(*) from songwriter_drafts d, studio_draft_for('00000000-0000-0000-0000-00000000000d', 'boss@x.co', d.id) x where d.title = 'T1'), 1::bigint);
select tst.is('the reviewer cannot open a stranger''s', (select count(*) from ids, studio_draft_for('00000000-0000-0000-0000-00000000000b', 'pro2@x.co', ids.id)), 0::bigint);
insert into songwriter_reviews (draft_id, user_id, score_hook, score_originality, score_singability) select id, user_id, 50, 60, 70 from songwriter_drafts where title = 'T1';
set role authenticated; set app.uid = '00000000-0000-0000-0000-00000000000d';
select tst.is('a teammate''s review stays theirs', (select count(*) from songwriter_reviews), 0::bigint);
-- The seat is removed, or the plan ends
reset role; delete from team_seats; update memberships set status = 'canceled' where user_id = '00000000-0000-0000-0000-00000000000a'; set role authenticated;
select tst.is('a writer who leaves takes the draft along', (select count(*) from songwriter_drafts where title = 'T1'), 0::bigint);
set app.uid = '00000000-0000-0000-0000-00000000000a';
select tst.is('a canceled member still reads their own', (select count(*) from songwriter_drafts), 2::bigint);
select tst.no('a canceled member cannot add', $$insert into songwriter_drafts (title) values ('x')$$);
delete from songwriter_drafts where version = 1;
select tst.is('and can delete; v2 stays', (select count(*) from songwriter_drafts), 1::bigint);
\echo ALL GOOD
