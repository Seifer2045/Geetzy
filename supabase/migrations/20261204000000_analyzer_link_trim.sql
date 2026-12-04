-- Geetzy — Video analyzer: download from a link + trim & crop before measuring (2026-12-04).
-- Needs 20261203000000_analyzer_crop.sql. Safe to run twice.
--
-- source_kind      'upload' (admin's file) or 'link' (the backend downloads source_url with yt-dlp)
-- source_url       YouTube / Shorts / Instagram Reel link (link rows only)
-- title            the video's title from the site (link rows)
-- source_duration  length of the whole file in seconds (max 60)
-- trim_start/end   the part the admin chose on the Prepare screen (max 30 s); the analyzer only reads that part
-- stage download   the backend is fetching the link
-- stage prepare    waiting for the admin to trim and crop (status 'ready')

alter table public.video_analyses add column if not exists source_kind text not null default 'upload';
alter table public.video_analyses add column if not exists source_url text;
alter table public.video_analyses add column if not exists title text;
alter table public.video_analyses add column if not exists source_duration real;
alter table public.video_analyses add column if not exists trim_start real;
alter table public.video_analyses add column if not exists trim_end real;

-- empty until the download has finished
alter table public.video_analyses alter column video_path drop not null;

alter table public.video_analyses drop constraint if exists video_analyses_source_kind_check;
alter table public.video_analyses add constraint video_analyses_source_kind_check
  check (source_kind in ('upload', 'link') and (source_kind = 'upload' or source_url is not null));

alter table public.video_analyses drop constraint if exists video_analyses_stage_check;
alter table public.video_analyses add constraint video_analyses_stage_check
  check (stage in ('download', 'prepare', 'analyze', 'crop', 'design', 'repair', 'done'));

alter table public.video_analyses drop constraint if exists video_analyses_trim_check;
alter table public.video_analyses add constraint video_analyses_trim_check
  check ((trim_start is null and trim_end is null)
         or (trim_start >= 0 and trim_end - trim_start between 0.5 and 30.5));

-- the analyzer only measures after a download, so the path must be there for every later stage
alter table public.video_analyses drop constraint if exists video_analyses_path_check;
alter table public.video_analyses add constraint video_analyses_path_check
  check (stage = 'download' or video_path is not null);

-- 60 s of 1080p60 can pass 50 MB
update storage.buckets set file_size_limit = 104857600 where id = 'reference-videos';

-- cost log: count link downloads for the daily cap (no money is spent, but YouTube rate-limits servers)
alter table public.ai_requests drop constraint if exists ai_requests_kind_check;
alter table public.ai_requests add constraint ai_requests_kind_check
  check (kind in ('lyrics', 'song', 'image', 'movie', 'video', 'analyze', 'download'));
