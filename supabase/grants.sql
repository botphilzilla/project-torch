-- TORCH: table permissions for the website. Run this once in Supabase > SQL Editor (safe to run again).
-- New Supabase projects don't give the website's roles access to new tables, so saving a Torchbearer name failed
-- with "permission denied for table torchbearers". Row level security still decides WHICH rows each person can touch:
-- these grants only open the door; the policies in torchbearers.sql, scripture.sql and games.sql guard every row.
grant usage on schema public to anon, authenticated;

grant select on public.torchbearers to anon, authenticated;
grant insert, update on public.torchbearers to authenticated;

grant select, insert, update, delete on public.follows to authenticated;
grant select, insert, update, delete on public.song_votes to authenticated;

grant insert on public.newsletter to anon, authenticated;
grant select, update on public.newsletter to authenticated;

grant select on public.reviews to anon, authenticated;
grant insert, update, delete on public.reviews to authenticated;

grant select on public.song_scripture to anon, authenticated;
grant insert, update on public.song_scripture to authenticated;

do $$ begin
  if to_regclass('public.game_scores') is not null then
    execute 'grant select, insert on public.game_scores to authenticated';
    execute 'grant usage, select on sequence public.game_scores_id_seq to authenticated';
  end if;
end $$;
