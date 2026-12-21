-- Bible Trivia: harder questions are worth more (Philip, Dec 21): Easy x1, Medium x1.5, Scholar x2.5,
-- so the top possible trivia score is now 10 x 150 x 2.5 = 3750. Weekly 10 keeps its 1500 cap.
alter table public.game_scores drop constraint if exists game_scores_cap;
alter table public.game_scores add constraint game_scores_cap check (score <= case game
  when 'higher' then 500 when 'manna' then 20000
  when 'trivia' then 3750 when 'trivia_ot' then 3750 when 'trivia_nt' then 3750
  else 1500 end);
