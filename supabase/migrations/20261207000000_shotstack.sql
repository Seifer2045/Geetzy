-- Geetzy — Shotstack replaces JSON2Video (2026-11-27, ADR-015)
-- Videos are rendered by the Shotstack Edit API (stage = free sandbox now, v1 = production later).
-- Templates (templates.movie_json) are now Shotstack Edit JSON: {"timeline": {"tracks": [...]}} with our placeholders.
-- The key lives only on the backend (env SHOTSTACK_API_KEY, SHOTSTACK_ENV); this table only tracks it for the admin.

-- API key row shown in the admin (/api-keys)
insert into public.api_providers (provider, label, env_var)
values ('shotstack', 'Shotstack (video render)', 'SHOTSTACK_API_KEY')
on conflict (provider) do update set label = excluded.label, env_var = excluded.env_var;
delete from public.api_providers where provider = 'json2video';

-- which service rendered a job / which engine a template uses
alter table public.render_jobs alter column provider set default 'shotstack';
alter table public.templates alter column engine set default 'shotstack';
update public.templates set engine = 'shotstack' where engine = 'json2video';

comment on column public.templates.movie_json is
  'Video design: Shotstack Edit JSON (timeline.tracks[].clips[]) with placeholders {{photo_N}} {{name}} {{sender}} {{fun_fact}} {{occasion}} {{audio}} {{background}}. Checked by backend app/video/shotstack_template.py.';
comment on column public.render_jobs.provider_project_id is 'Shotstack render id (older rows: JSON2Video project id).';
