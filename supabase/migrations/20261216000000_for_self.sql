-- "For me / Someone else" (2026-12-03): a user can make a video about themselves.
-- For me = gifts.for_self, no sender (sender_name ''), the video drops its "With love, …" sign-off and the song has no "from".
-- profiles.my_dates remembers the user's own dates for next time: {"birthday": {"day": 1, "month": 12, "year": null}, ...}.

alter table public.gifts add column if not exists for_self boolean not null default false;

-- The sender may now be empty, but only for a video made for yourself.
alter table public.gifts drop constraint if exists gifts_sender_name_check;
alter table public.gifts add constraint gifts_sender_name_check check (char_length(sender_name) <= 20);
alter table public.gifts drop constraint if exists gifts_sender_needed_check;
alter table public.gifts add constraint gifts_sender_needed_check check (for_self or char_length(sender_name) >= 1);

alter table public.profiles add column if not exists my_dates jsonb not null default '{}'::jsonb;

-- Same as 20261214000000_occasion_date.sql, plus p_for_self. The signature changes, so the old ones are dropped first
-- (the 9-argument one too: on production only the columns of 20261214000000 were applied, not its function).
drop function if exists public.create_gift(uuid, text, text, text, text, text[], jsonb, smallint, smallint);
drop function if exists public.create_gift(uuid, text, text, text, text, text[], jsonb, smallint, smallint, smallint);

create or replace function public.create_gift(
  p_user_id uuid,
  p_template_id text,
  p_recipient_name text,
  p_sender_name text,
  p_fun_fact text,
  p_photo_paths text[],
  p_song jsonb,
  p_birth_day smallint default null,
  p_birth_month smallint default null,
  p_birth_year smallint default null,
  p_for_self boolean default false
) returns public.gifts
language plpgsql as $$
declare
  t public.templates;
  g public.gifts;
begin
  if exists (select 1 from public.profiles where id = p_user_id and blocked_at is not null) then
    raise exception 'blocked';
  end if;

  select * into t from public.templates where id = p_template_id and is_active and status = 'published';
  if not found then
    raise exception 'template_not_found';
  end if;
  if coalesce(array_length(p_photo_paths, 1), 0) not between t.photos_min and t.photos_max then
    raise exception 'photo_count';
  end if;

  insert into public.gifts (user_id, template_id, occasion, recipient_name, sender_name, fun_fact, birth_day, birth_month, birth_year,
                            for_self, price_inr, progress, design)
  select p_user_id, t.id, t.occasion, p_recipient_name, case when p_for_self then '' else p_sender_name end, coalesce(p_fun_fact, ''),
         p_birth_day, p_birth_month, p_birth_year, coalesce(p_for_self, false),
         coalesce(t.custom_price_inr, pt.price_inr), 0.05,
         jsonb_build_object(
           'movie_json', t.movie_json, 'song_json', t.song_json, 'duration_sec', t.duration_sec,
           'color_from', t.color_from, 'color_to', t.color_to, 'render_config', t.render_config,
           'video_prompt', t.video_prompt, 'updated_at', t.updated_at,
           'bgvideo_path', t.bgvideo_path, 'bgvideo_mode', t.bgvideo_mode, 'bgvideo_window', t.bgvideo_window
         )
  from public.price_tiers pt where pt.id = t.price_tier_id
  returning * into g;

  insert into public.gift_photos (gift_id, storage_path, position)
  select g.id, path, (ord - 1)::smallint
  from unnest(p_photo_paths) with ordinality as u(path, ord);

  if p_song is not null then
    insert into public.gift_songs (
      gift_id, source, mood, singer, version, lyrics,
      upload_path, upload_file_name, upload_duration_sec, trim_start_sec, fade,
      audio_path, prefs
    ) values (
      g.id,
      (p_song ->> 'source')::public.song_source,
      (p_song ->> 'mood')::public.song_mood,
      (p_song ->> 'singer')::public.song_singer,
      (p_song ->> 'version')::smallint,
      nullif(p_song ->> 'lyrics', ''),
      p_song ->> 'upload_path',
      p_song ->> 'upload_file_name',
      (p_song ->> 'upload_duration_sec')::real,
      coalesce((p_song ->> 'trim_start_sec')::real, 0),
      coalesce((p_song ->> 'fade')::boolean, true),
      nullif(p_song ->> 'audio_path', ''),
      p_song -> 'prefs'
    );
  end if;

  return g;
end $$;
revoke execute on function public.create_gift from public, anon, authenticated;
