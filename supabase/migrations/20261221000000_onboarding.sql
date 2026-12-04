-- Onboarding (the screen right after login): the user confirms their name, gives their date of birth and picks
-- the app language. `onboarded_at` null = the app shows the onboarding screen (existing users see it once too).
-- birth_date also pre-fills "For me" birthday videos when my_dates has no birthday yet. No age check (by choice).
alter table public.profiles
  add column if not exists birth_date date,
  add column if not exists onboarded_at timestamptz;
