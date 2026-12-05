-- Slim reads (2026-12-05): the catalogue no longer reads a template's whole design.
--
-- /templates, /home and /templates/{id} used `select *`, which pulls `movie_json` (up to ~80 KB per template) from the
-- database on every cache refresh. The only thing the API took from it was "does the design show a date, and a year?"
-- (the app then asks the user for theirs). Those two answers are now stored, and kept in step by a trigger, so every
-- writer (admin, backend scripts, the analyzer) is covered without changing any code.
--
-- Run this BEFORE deploying the backend that selects `needs_date` / `needs_year`.

alter table public.templates
  add column if not exists needs_date boolean not null default false,   -- the design uses {{birth_day}} / {{birth_month}} / {{birth_date}} / {{date_year}}
  add column if not exists needs_year boolean not null default false;   -- the design uses {{date_year}}

-- Same rule as backend/app/video/shotstack_template.py (MARKER, BIRTH_MARKERS, uses_birthday, uses_year):
-- a placeholder is {{ name }} with optional spaces. Keep both in step.
create or replace function public.templates_date_flags() returns trigger
language plpgsql set search_path = '' as $$
declare
  v_text text := coalesce(new.movie_json::text, '');
begin
  new.needs_date := v_text ~ '\{\{\s*(birth_day|birth_month|birth_date|date_year)\s*\}\}';
  new.needs_year := v_text ~ '\{\{\s*date_year\s*\}\}';
  return new;
end $$;

drop trigger if exists templates_date_flags on public.templates;
create trigger templates_date_flags before insert or update of movie_json on public.templates
  for each row execute function public.templates_date_flags();

-- Fill the flags for the templates that exist. User triggers are switched off for this one statement so that it does not
-- bump updated_at or run the publish guard; it only sets the two new columns.
alter table public.templates disable trigger user;
update public.templates
   set needs_date = coalesce(movie_json::text, '') ~ '\{\{\s*(birth_day|birth_month|birth_date|date_year)\s*\}\}',
       needs_year = coalesce(movie_json::text, '') ~ '\{\{\s*date_year\s*\}\}'
 where movie_json is not null;
alter table public.templates enable trigger user;
