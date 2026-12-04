-- Original audio (2026-12-02): the Video analyzer can keep the reference video's own sound as the template's song.
-- The admin's browser cuts the chosen part to a WAV (the backend has no ffmpeg) and uploads it to the PUBLIC bucket
-- template-media (templates/_incoming/song-<uuid>.wav). "Create template from this" then makes a "Same song for all"
-- template that plays that file: no ElevenLabs, no spoken name, users may still upload their own song.

-- The kept sound of the analysed part (null = no original audio: the template gets an AI song).
alter table public.video_analyses add column if not exists audio_path text;

-- "Same song for all" (song_mode = 'fixed'): where the shared song comes from.
--   generated = made by ElevenLabs ("Generate song"), may have spoken-name timing (song_json)
--   file      = the admin's own file (e.g. the reference video's audio), played as it is
alter table public.templates add column if not exists song_source text not null default 'generated';
alter table public.templates drop constraint if exists templates_song_source_check;
alter table public.templates add constraint templates_song_source_check check (song_source in ('generated', 'file'));
