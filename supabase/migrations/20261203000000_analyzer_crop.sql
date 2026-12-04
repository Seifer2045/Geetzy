-- Geetzy — Video analyzer: the 9:16 picture area inside a 16:9 upload (2026-12-03). Needs 20261202000000_video_analyzer.sql.
-- Safe to run twice.
--
-- crop        the admin's own picture area {x, y, w, h} in source pixels (null = detected automatically by frame.py)
-- stage crop  the job stopped before Grok because the detected area is uncertain: the admin confirms or moves it

alter table public.video_analyses add column if not exists crop jsonb;

alter table public.video_analyses drop constraint if exists video_analyses_stage_check;
alter table public.video_analyses add constraint video_analyses_stage_check
  check (stage in ('analyze', 'crop', 'design', 'repair', 'done'));

alter table public.video_analyses drop constraint if exists video_analyses_crop_check;
alter table public.video_analyses add constraint video_analyses_crop_check
  check (crop is null or (jsonb_typeof(crop) = 'array' and jsonb_array_length(crop) = 4));
