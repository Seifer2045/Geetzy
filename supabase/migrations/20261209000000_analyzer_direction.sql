-- Geetzy — Video analyzer: the admin's directions for Grok (2026-11-27)
-- Free text written at upload / on the Prepare screen / next to "Design again", e.g. "gold elegant title, 4 photos, slower cuts".
-- The backend puts it into Grok's prompt (reverse/design.py) when it writes the Shotstack template. Additive only.

alter table public.video_analyses
  add column if not exists direction text not null default '';

comment on column public.video_analyses.direction is 'Admin directions for Grok when it writes the Shotstack template (max 1000 chars).';
