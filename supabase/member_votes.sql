-- Launch day, after memberships.sql. Replaces one live function, song_vote_counts, so a member's vote counts twice in the
-- community total on song pages. Chart ranks never read votes. To undo it, run song_vote_counts from torchbearers.sql.
create or replace function public.song_vote_counts(ids text[])
returns table (song_id text, up bigint, down bigint)
language sql stable security definer set search_path = public as $$
  select v.song_id, coalesce(sum(w.n) filter (where v.v = 1), 0)::bigint, coalesce(sum(w.n) filter (where v.v = -1), 0)::bigint
  from song_votes v cross join lateral (select case when paid_tier(v.user_id) >= 1 then 2 else 1 end as n) w
  where v.song_id = any(ids[1:200]) group by v.song_id
$$;
grant execute on function public.song_vote_counts(text[]) to anon, authenticated;
