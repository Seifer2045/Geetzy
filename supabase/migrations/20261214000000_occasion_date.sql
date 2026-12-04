-- Custom date for every occasion (2026-12-02): the date feature (20261210000000_birthday_date.sql) is no longer only a
-- birthday. A design showing {{birth_day}} / {{birth_month}} / {{birth_date}} asks the user for THEIR date: a birthday, an
-- anniversary or another special day. New {{date_year}} also asks for the year. Names keep "birth" (saved designs, installed apps).

-- What the date in a template is, for the app's wording. null = automatic from the category
-- (birthday -> birthday, anniversary -> anniversary, anything else -> special).
alter table public.templates add column if not exists date_kind text;
alter table public.templates drop constraint if exists templates_date_kind_check;
alter table public.templates add constraint templates_date_kind_check check (date_kind in ('birthday', 'anniversary', 'special'));

-- The user's year, only for designs that show {{date_year}}.
alter table public.gifts add column if not exists birth_year smallint check (birth_year between 1900 and 2100);

-- "Favourite Person Birthday" sits in Apology but is a birthday template: keep calling its date a birthday.
update public.templates set date_kind = 'birthday' where id = 'TPL-AP-8024';

-- Same as 20261210000000_birthday_date.sql, plus p_birth_year. The signature changes, so the old one is dropped first.
drop function if exists public.create_gift(uuid, text, text, text, text, text[], jsonb, smallint, smallint);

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
  p_birth_year smallint default null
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
                            price_inr, progress, design)
  select p_user_id, t.id, t.occasion, p_recipient_name, p_sender_name, coalesce(p_fun_fact, ''), p_birth_day, p_birth_month, p_birth_year,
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
