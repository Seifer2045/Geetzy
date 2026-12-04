-- Geetzy — Unsplash stand-in photos for template previews (2026-11-27, ADR-017)
-- The backend fills a template PREVIEW's photo slots with real photos from Unsplash (never a user's gift).
-- The chosen photos are saved here so later previews reuse them (Unsplash demo apps get 50 requests per hour).

alter table public.templates
  add column if not exists sample_query  text not null default '',   -- admin's own search words; '' = from category + style
  add column if not exists sample_photos jsonb;                       -- {"query", "photos": [{id, raw_url, author, author_url, photo_url, download_location}]}

comment on column public.templates.sample_query is 'Search words for the Unsplash stand-in photos of the preview. Empty = picked from the category and style.';
comment on column public.templates.sample_photos is 'Unsplash photos used in this template''s preview (hotlinked) with photographer credits. Cleared = search again on the next preview.';

insert into public.api_providers (provider, label, env_var)
values ('unsplash', 'Unsplash (sample photos for previews)', 'UNSPLASH_ACCESS_KEY')
on conflict (provider) do update set label = excluded.label, env_var = excluded.env_var;
