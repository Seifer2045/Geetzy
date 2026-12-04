-- Song modes (2026-11-30): four clear modes, "User chooses" (both) is removed.
--   ai     = AI song: ElevenLabs makes the preview song AND a personal song for every gift.
--   fixed  = Same song for all: ONE ElevenLabs song per template (admin "Generate song"), reused by every gift;
--            the app user may swap in their own uploaded song instead.
--   upload = User's own song: the user uploads a song; no ElevenLabs at all (admin may upload a preview sample).
--   none   = No song: silent video, the app skips the song step.

update public.templates set song_mode = 'ai' where song_mode = 'both';

alter table public.templates drop constraint if exists templates_song_mode_check;
alter table public.templates add constraint templates_song_mode_check check (song_mode in ('ai', 'upload', 'fixed', 'none'));
alter table public.templates alter column song_mode set default 'ai';

-- A template can only go live once its art + preview are ready, its shared song is ready,
-- and a "Same song for all" template actually has its song.
create or replace function public.templates_publish_guard() returns trigger
language plpgsql as $$
begin
  if new.status = 'published' and new.layout_id is not null
     and (new.art_status <> 'ready' or new.preview_status <> 'ready') then
    raise exception 'template_not_ready';
  end if;
  if new.status = 'published' and new.movie_json is not null and new.movie_status <> 'ready' then
    raise exception 'template_not_ready';
  end if;
  if new.status = 'published' and new.song_json is not null and new.song_status <> 'ready' then
    raise exception 'template_not_ready';
  end if;
  if new.status = 'published' and new.song_mode = 'fixed' and new.default_song_path is null then
    raise exception 'template_not_ready';
  end if;
  return new;
end $$;
