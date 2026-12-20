-- TORCH: artist dashboard numbers for verified artists and their labels. Run once in Supabase > SQL Editor (safe to run again).
-- Fans' follows stay private: this only returns COUNTS, never who follows. Only someone who can edit the artist
-- (approved artist claim, or an approved label whose roster has them) gets an answer; everyone else gets an error.
create or replace function public.artist_dash(k text, ids text[] default '{}')
returns jsonb language plpgsql stable security definer set search_path = public as $$
declare r jsonb;
begin
  if not public.can_edit(k) then raise exception 'not allowed'; end if;
  select jsonb_build_object(
    'followers', (select count(*) from follows where kind = 'artist' and key = k),
    'followers_30d', (select count(*) from follows where kind = 'artist' and key = k and created_at > now() - interval '30 days'),
    'follow_weeks', coalesce((select jsonb_agg(jsonb_build_object('w', w, 'n', n) order by w) from (
        select to_char(date_trunc('week', created_at), 'YYYY-MM-DD') w, count(*) n from follows
        where kind = 'artist' and key = k and created_at > now() - interval '26 weeks' group by 1) x), '[]'::jsonb),
    'saves', coalesce((select jsonb_object_agg(split_part(key, '.', 2), n) from (
        select key, count(*) n from follows where kind = 'song' and key like k || '.%' group by key) x), '{}'::jsonb),
    'votes', coalesce((select jsonb_object_agg(song_id, jsonb_build_object('up', up, 'down', dn)) from (
        select v.song_id, count(*) filter (where v.v = 1) up, count(*) filter (where v.v = -1) dn
        from song_votes v where v.song_id = any(ids[1:300]) group by v.song_id) x), '{}'::jsonb),
    'reviews', (select count(*) from reviews where artist_key = k and not hidden),
    'rating', (select round(avg(rating)::numeric / 2, 2) from reviews where artist_key = k and not hidden),
    'testimonies', (select count(*) from testimonies where artist_key = k and not hidden),
    'recent_reviews', coalesce((select jsonb_agg(x) from (
        select song_id, rating, body, updated_at from reviews where artist_key = k and not hidden and body is not null
        order by updated_at desc limit 5) x), '[]'::jsonb),
    'recent_testimonies', coalesce((select jsonb_agg(x) from (
        select song_id, body, created_at from testimonies where artist_key = k and not hidden
        order by created_at desc limit 5) x), '[]'::jsonb)
  ) into r;
  return r;
end $$;
revoke all on function public.artist_dash(text, text[]) from public;
grant execute on function public.artist_dash(text, text[]) to authenticated;
