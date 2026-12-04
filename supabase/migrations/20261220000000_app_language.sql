-- App language (English / हिन्दी): the language of the app's screens, saved on the profile so the
-- "video ready / failed" pushes and inbox items are written in it. Set by the app (PATCH /me appLanguage).
-- Not the song language (that is gift_songs prefs.language).
alter table public.profiles
  add column if not exists app_language text not null default 'en'
  check (app_language in ('en', 'hi'));
