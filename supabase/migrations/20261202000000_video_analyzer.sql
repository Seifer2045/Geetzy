-- Geetzy — Video analyzer (admin): upload a reference video, the backend measures it (OpenCV) and Grok writes a JSON2Video
-- template from it (2026-12-02). Needs 20261201000000_xai_fixer.sql first. Safe to run twice.

-- ─────────────────────────────────────────────────────────── private bucket: reference videos + their contact sheets
-- PRIVATE on purpose: reference videos are other people's work. Only the admin server (signed upload URL) writes and only
-- the backend / admin server (secret key, signed URLs) read.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('reference-videos', 'reference-videos', false, 52428800,
        array['video/mp4', 'video/quicktime', 'video/webm', 'image/jpeg'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit,
                               allowed_mime_types = excluded.allowed_mime_types;

-- ─────────────────────────────────────────────────────────── one row per uploaded reference video
create table if not exists public.video_analyses (
  id                uuid primary key default gen_random_uuid(),
  created_by        uuid references auth.users (id) on delete set null,
  status            text not null default 'queued' check (status in ('queued', 'running', 'ready', 'error')),
  stage             text not null default 'analyze' check (stage in ('analyze', 'design', 'repair', 'done')),
  error             text,
  video_path        text not null,                 -- in reference-videos
  file_name         text,
  size_bytes        bigint,
  duration_sec      real,                          -- measured in the browser before upload (the backend re-checks)
  bpm               real,                          -- song tempo, measured in the browser (null = unknown)
  measurements      jsonb,                         -- OpenCV: shots, fades, pop-ins, motion, overlays (app/reverse/analyze.py)
  sheet_paths       text[] not null default '{}',  -- contact sheets in reference-videos (what Grok looked at)
  breakdown         jsonb,                         -- Grok: what the video is, shot by shot, text, music, what was left out
  form              jsonb,                         -- Grok + us: name, description, style, photos, duration, song prompt
  movie_json        jsonb,                         -- the JSON2Video template (placeholders {{photo_1}} …)
  validation_errors text[] not null default '{}',  -- what the checker still finds (empty = ready to use)
  model             text,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);
create index if not exists video_analyses_created_idx on public.video_analyses (created_at desc);
create index if not exists video_analyses_status_idx on public.video_analyses (status, updated_at);
alter table public.video_analyses enable row level security;   -- no policies: admin server + backend use the secret key

drop trigger if exists video_analyses_updated_at on public.video_analyses;
create trigger video_analyses_updated_at before update on public.video_analyses
  for each row execute function public.set_updated_at();

-- DB → backend: a row that becomes 'queued' (new upload, Retry, or the design asking for a repair run) starts the job.
create or replace function public.dispatch_video_analysis() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.status = 'queued' and (tg_op = 'INSERT' or old.status is distinct from 'queued') then
    perform public.call_backend('/internal/analyses/' || new.id || '/run');
  end if;
  return new;
end $$;
revoke execute on function public.dispatch_video_analysis() from public, anon, authenticated;
drop trigger if exists video_analyses_dispatch on public.video_analyses;
create trigger video_analyses_dispatch after insert or update of status on public.video_analyses
  for each row execute function public.dispatch_video_analysis();

-- ─────────────────────────────────────────────────────────── cost log: the analyzer's Grok calls
alter table public.ai_requests drop constraint if exists ai_requests_kind_check;
alter table public.ai_requests add constraint ai_requests_kind_check
  check (kind in ('lyrics', 'song', 'image', 'movie', 'video', 'analyze'));

update public.api_providers set label = 'xAI Grok (JSON fixer, video analyzer)' where provider = 'xai';
