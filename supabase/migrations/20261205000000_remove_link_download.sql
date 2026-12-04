-- Geetzy — Video analyzer: remove the link download (2026-12-05). YouTube blocks downloads from Vercel, so the feature was
-- not reliable. Trim + crop (Prepare screen) stay. Needs 20261204000000_analyzer_link_trim.sql. Safe to run twice.

-- a half-finished link row has no video: nothing to keep
delete from public.video_analyses where stage = 'download' or video_path is null;

alter table public.video_analyses drop constraint if exists video_analyses_source_kind_check;
alter table public.video_analyses drop constraint if exists video_analyses_path_check;
alter table public.video_analyses drop column if exists source_kind;
alter table public.video_analyses drop column if exists source_url;
alter table public.video_analyses drop column if exists title;

alter table public.video_analyses alter column video_path set not null;

alter table public.video_analyses drop constraint if exists video_analyses_stage_check;
alter table public.video_analyses add constraint video_analyses_stage_check
  check (stage in ('prepare', 'analyze', 'crop', 'design', 'repair', 'done'));

-- ai_requests keeps allowing kind 'download' so the old log rows stay valid
