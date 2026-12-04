-- "Same song for all" templates are saved first and get their song later ("Generate song"), so a fixed template
-- may have no song while it is a draft. Publishing still needs the song (templates_publish_guard, 20261211000000).
alter table public.templates drop constraint if exists templates_fixed_song_check;
