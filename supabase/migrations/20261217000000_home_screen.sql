-- Home screen list + tags (2026-12-03).
-- The admin picks which templates the app's Home screen shows, drags them into order and gives each ONE tag
-- (Trending, New, Amazing, Retro, … more tags are made in the admin). The app reads it through GET /home.
-- Also: the "Apology" category is shown as "Couple" (the slug / occasion 'apology' stays: old gifts and apps keep working).

-- ─────────────────────────────────────────────────────────── tags
create table public.template_tags (
  id          uuid primary key default gen_random_uuid(),
  name        text not null check (char_length(name) between 1 and 20),
  tone        text not null default 'brand' check (tone in ('brand', 'gold', 'pink', 'success', 'light', 'dark')),
  emoji       text not null default '' check (char_length(emoji) <= 8),
  sort_order  integer not null default 0,
  is_active   boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create unique index template_tags_name_key on public.template_tags (lower(name));
create trigger template_tags_updated_at before update on public.template_tags
  for each row execute function public.set_updated_at();
alter table public.template_tags enable row level security;  -- no policies: backend + admin use the service key

insert into public.template_tags (name, tone, emoji, sort_order) values
  ('Trending', 'gold',    '🔥', 10),
  ('New',      'success', '✨', 20),
  ('Amazing',  'brand',   '💫', 30),
  ('Retro',    'pink',    '📼', 40);

-- ─────────────────────────────────────────────────────────── the Home screen list
create table public.home_templates (
  id           uuid primary key default gen_random_uuid(),
  template_id  text not null unique references public.templates (id) on delete cascade,
  tag_id       uuid references public.template_tags (id) on delete set null,
  sort_order   integer not null default 0,
  created_at   timestamptz not null default now()
);
create index home_templates_order_idx on public.home_templates (sort_order);
alter table public.home_templates enable row level security;

-- start with today's Home: the published trending templates, tagged Trending
insert into public.home_templates (template_id, tag_id, sort_order)
select t.id, (select id from public.template_tags where name = 'Trending'), row_number() over (order by t.sort_order, t.id) * 10
from public.templates t
where t.trending and t.is_active and t.status = 'published'
on conflict (template_id) do nothing;

-- ─────────────────────────────────────────────────────────── drag-and-drop ordering (one UPDATE)
create or replace function public.admin_reorder(p_table text, p_ids text[]) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if p_table = 'categories' then
    update public.categories c set sort_order = u.ord * 10
      from unnest(p_ids) with ordinality as u(id, ord) where c.id::text = u.id;
  elsif p_table = 'templates' then
    update public.templates t set sort_order = u.ord * 10
      from unnest(p_ids) with ordinality as u(id, ord) where t.id = u.id;
  elsif p_table = 'home_templates' then
    update public.home_templates h set sort_order = u.ord * 10
      from unnest(p_ids) with ordinality as u(id, ord) where h.id::text = u.id;
  elsif p_table = 'template_tags' then
    update public.template_tags g set sort_order = u.ord * 10
      from unnest(p_ids) with ordinality as u(id, ord) where g.id::text = u.id;
  else
    raise exception 'bad_table';
  end if;
end $$;
revoke execute on function public.admin_reorder from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── Apology -> Couple (display only)
update public.categories
set name = 'Couple', emoji = '💑', color_from = '#FF4D8D', color_to = '#C04CF0'
where slug = 'apology';
