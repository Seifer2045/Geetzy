-- Notifications (2026-12-03): push notifications (Firebase Cloud Messaging), the in-app Notifications screen,
-- admin campaigns (a push, or a pop-up: scratch card / update the app / notice) and scratch-card vouchers.
--
-- Who writes what: the backend (service key) and the admin dashboard (service key). RLS is on everywhere and there
-- are NO policies: the app reads all of this through the API only.
--   devices        one row per phone (FCM token), registered by the app after sign-in
--   campaigns      one row per admin message (push or pop-up), sent / scheduled by the backend
--   notifications  the per-user inbox (admin pushes + "video ready" / "video failed")
--   popup_states   what one user did with one pop-up (seen, closed, scratched + the result)
--   user_rewards   discount vouchers won on scratch cards (free videos go to profiles.free_credits)

-- ─────────────────────────────────────────────────────────── devices
create table public.devices (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.profiles (id) on delete cascade,
  fcm_token    text not null unique check (char_length(fcm_token) between 20 and 4096),
  platform     text not null default 'android' check (platform in ('android', 'ios')),
  app_version  text check (char_length(app_version) <= 20),
  version_num  integer,                      -- 1.3.2 → 10302 (major·10000 + minor·100 + patch), for version filters
  created_at   timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  disabled_at  timestamptz                   -- FCM said the token is dead (app removed / token rotated)
);
create index devices_user_idx on public.devices (user_id) where disabled_at is null;
alter table public.devices enable row level security;

-- The Profile → Notifications switch. Off = no pushes (the inbox still fills, pop-ups still show).
alter table public.profiles add column push_enabled boolean not null default true;

-- ─────────────────────────────────────────────────────────── campaigns (admin messages)
create table public.campaigns (
  id           uuid primary key default gen_random_uuid(),
  kind         text not null check (kind in ('push', 'popup')),
  popup_type   text check (popup_type in ('scratch', 'update', 'info')),
  title        text not null check (char_length(title) between 1 and 65),
  body         text not null default '' check (char_length(body) <= 240),
  image_path   text,                         -- template-media bucket (public): notifications/<uuid>.<ext>
  cta_label    text check (char_length(cta_label) <= 24),
  cta_route    text check (char_length(cta_route) <= 200),   -- app path: /, /library, /template/TPL-1, …
  -- {"type": "all" | "user" | "segment", "user_id", "segment": "new_7d" | "never_paid" | "unpaid_preview",
  --  "min_version": "1.2.0", "max_version": "1.4.0"}
  audience     jsonb not null default '{"type": "all"}'::jsonb,
  also_push    boolean not null default false,   -- a pop-up can also go out as a push + inbox row
  -- scratch card: {"kind": "credit" | "discount", "credits", "percent_off", "amount_off", "valid_days", "win_chance"}
  reward       jsonb,
  -- update pop-up: {"force": bool, "min_version": "1.3.0", "store_url"}
  update_cfg   jsonb,
  schedule_at  timestamptz,                  -- null = now
  ends_at      timestamptz,                  -- pop-ups: stop showing after this
  status       text not null default 'scheduled'
               check (status in ('draft', 'scheduled', 'sending', 'sent', 'cancelled', 'failed')),
  inbox_done   boolean not null default false,  -- inbox rows written (fan-out runs once)
  cursor       uuid,                         -- last device id pushed: a big send continues where it stopped
  lease_until  timestamptz,                  -- one sender at a time (direct call + sweep may overlap)
  targeted     integer not null default 0,
  sent         integer not null default 0,
  failed       integer not null default 0,
  error        text,
  created_by   uuid references auth.users (id) on delete set null,
  sent_at      timestamptz,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  check ((kind = 'popup') = (popup_type is not null)),
  check (popup_type is distinct from 'scratch' or reward is not null),
  check (popup_type is distinct from 'update' or update_cfg is not null)
);
create index campaigns_created_idx on public.campaigns (created_at desc);
create index campaigns_due_idx on public.campaigns (status, schedule_at) where status in ('scheduled', 'sending');
create index campaigns_live_popups_idx on public.campaigns (created_at) where kind = 'popup' and status in ('sending', 'sent');
create trigger campaigns_updated_at before update on public.campaigns
  for each row execute function public.set_updated_at();
alter table public.campaigns enable row level security;

-- ─────────────────────────────────────────────────────────── inbox
create table public.notifications (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles (id) on delete cascade,
  campaign_id uuid references public.campaigns (id) on delete cascade,
  gift_id     uuid references public.gifts (id) on delete cascade,
  kind        text not null check (kind in ('admin', 'video_ready', 'video_failed')),
  title       text not null,
  body        text not null default '',
  image_path  text,
  route       text,
  dedupe_key  text unique,                   -- gift:<id>:ready, campaign:<id>:<user>: a retried step never notifies twice
  read_at     timestamptz,
  created_at  timestamptz not null default now()
);
create index notifications_user_idx on public.notifications (user_id, created_at desc);
create index notifications_unread_idx on public.notifications (user_id) where read_at is null;
create index notifications_campaign_idx on public.notifications (campaign_id) where campaign_id is not null;
alter table public.notifications enable row level security;

-- ─────────────────────────────────────────────────────────── pop-ups: what each user did
create table public.popup_states (
  campaign_id uuid not null references public.campaigns (id) on delete cascade,
  user_id     uuid not null references public.profiles (id) on delete cascade,
  seen_at     timestamptz,
  closed_at   timestamptz,
  claimed_at  timestamptz,                   -- scratch card scratched (won or not)
  won         boolean,
  reward      jsonb,                         -- what was won, as shown to the user
  primary key (campaign_id, user_id)
);
create index popup_states_user_idx on public.popup_states (user_id);
alter table public.popup_states enable row level security;

-- ─────────────────────────────────────────────────────────── vouchers
create table public.user_rewards (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles (id) on delete cascade,
  campaign_id uuid references public.campaigns (id) on delete set null,
  kind        text not null default 'discount' check (kind = 'discount'),
  percent_off integer check (percent_off between 1 and 100),
  amount_off  integer check (amount_off between 1 and 10000),
  expires_at  timestamptz not null,
  used_at     timestamptz,
  gift_id     uuid references public.gifts (id) on delete set null,
  created_at  timestamptz not null default now(),
  check ((percent_off is null) <> (amount_off is null))
);
create index user_rewards_open_idx on public.user_rewards (user_id, expires_at) where used_at is null;
alter table public.user_rewards enable row level security;

-- ─────────────────────────────────────────────────────────── audience
-- "1.3.2" → 10302; null for anything else.
create or replace function public.version_num(p_version text) returns integer
language sql immutable set search_path = '' as $$
  select case when p_version ~ '^\d{1,3}(\.\d{1,2}){0,2}$' then
    split_part(p_version, '.', 1)::int * 10000
    + coalesce(nullif(split_part(p_version, '.', 2), '')::int, 0) * 100
    + coalesce(nullif(split_part(p_version, '.', 3), '')::int, 0)
  end
$$;

-- Is this user in the audience (type + segment)? The app-version range is checked separately (devices / the app).
create or replace function public.user_in_audience(p_audience jsonb, p_user uuid) returns boolean
language plpgsql stable security definer set search_path = '' as $$
declare
  v_type text := coalesce(p_audience ->> 'type', 'all');
  v_seg  text := p_audience ->> 'segment';
begin
  if exists (select 1 from public.profiles where id = p_user and blocked_at is not null) then
    return false;
  end if;
  if v_type = 'all' then
    return true;
  elsif v_type = 'user' then
    return (p_audience ->> 'user_id')::uuid = p_user;
  elsif v_type = 'segment' then
    if v_seg = 'new_7d' then
      return exists (select 1 from public.profiles where id = p_user and created_at > now() - interval '7 days');
    elsif v_seg = 'never_paid' then
      return not exists (select 1 from public.payments where user_id = p_user and status = 'verified');
    elsif v_seg = 'unpaid_preview' then
      return exists (select 1 from public.gifts where user_id = p_user and status = 'preview_ready' and deleted_at is null);
    end if;
  end if;
  return false;
end $$;
revoke execute on function public.user_in_audience from public, anon, authenticated;

-- One page of devices to push to, after device id p_after (null = from the start), in id order.
create or replace function public.campaign_audience(p_campaign uuid, p_after uuid, p_limit integer)
returns table (device_id uuid, user_id uuid, fcm_token text)
language plpgsql stable security definer set search_path = '' as $$
declare
  c     public.campaigns;
  v_min integer;
  v_max integer;
begin
  select * into c from public.campaigns where id = p_campaign;
  if not found then
    return;
  end if;
  v_min := public.version_num(c.audience ->> 'min_version');
  v_max := public.version_num(c.audience ->> 'max_version');
  return query
    select d.id, d.user_id, d.fcm_token
      from public.devices d
      join public.profiles p on p.id = d.user_id
     where d.disabled_at is null
       and p.push_enabled
       and (p_after is null or d.id > p_after)
       and (v_min is null or d.version_num >= v_min)
       and (v_max is null or d.version_num <= v_max)
       and public.user_in_audience(c.audience, d.user_id)
     order by d.id
     limit greatest(1, least(p_limit, 1000));
end $$;
revoke execute on function public.campaign_audience from public, anon, authenticated;

-- Writes one inbox row per user in the audience (once; safe to call again). Returns how many users it reached.
-- A version range limits the inbox to users who have a phone on that version.
create or replace function public.campaign_fanout(p_campaign uuid) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  c     public.campaigns;
  v_min integer;
  v_max integer;
  v_n   integer;
begin
  select * into c from public.campaigns where id = p_campaign for update;
  if not found then
    raise exception 'campaign_not_found';
  end if;
  if c.inbox_done then
    return c.targeted;
  end if;
  v_min := public.version_num(c.audience ->> 'min_version');
  v_max := public.version_num(c.audience ->> 'max_version');
  insert into public.notifications (user_id, campaign_id, kind, title, body, image_path, route, dedupe_key)
  select p.id, c.id, 'admin', c.title, c.body, c.image_path, c.cta_route, 'campaign:' || c.id || ':' || p.id
    from public.profiles p
   where public.user_in_audience(c.audience, p.id)
     and ((v_min is null and v_max is null) or exists (
           select 1 from public.devices d
            where d.user_id = p.id
              and (v_min is null or d.version_num >= v_min)
              and (v_max is null or d.version_num <= v_max)))
  on conflict (dedupe_key) do nothing;
  get diagnostics v_n = row_count;
  update public.campaigns set inbox_done = true, targeted = v_n where id = c.id;
  return v_n;
end $$;
revoke execute on function public.campaign_fanout from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── scratch card
-- Atomic + idempotent: the first call decides (server-side odds) and gives the prize; later calls return the same result.
create or replace function public.claim_scratch(p_campaign uuid, p_user uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  c        public.campaigns;
  s        public.popup_states;
  v_won    boolean;
  v_reward jsonb;
  v_n      integer;
  v_days   integer;
  v_until  timestamptz;
begin
  select * into c from public.campaigns where id = p_campaign;
  if not found or c.popup_type is distinct from 'scratch' then
    raise exception 'not_a_scratch_card';
  end if;
  insert into public.popup_states (campaign_id, user_id, seen_at) values (p_campaign, p_user, now())
  on conflict (campaign_id, user_id) do nothing;
  select * into s from public.popup_states where campaign_id = p_campaign and user_id = p_user for update;
  if s.claimed_at is not null then
    return jsonb_build_object('won', s.won, 'reward', s.reward);
  end if;
  if c.status not in ('sending', 'sent') or (c.ends_at is not null and c.ends_at <= now()) then
    raise exception 'scratch_card_ended';
  end if;
  if not public.user_in_audience(c.audience, p_user) then
    raise exception 'not_for_this_user';
  end if;

  v_won := random() * 100 < coalesce((c.reward ->> 'win_chance')::numeric, 100);
  if v_won then
    if c.reward ->> 'kind' = 'credit' then
      v_n := least(greatest(coalesce((c.reward ->> 'credits')::int, 1), 1), 10);
      update public.profiles set free_credits = free_credits + v_n where id = p_user;
      insert into public.credit_grants (user_id, admin_id, kind, amount, note)
      values (p_user, null, 'credits', v_n, left('Scratch card: ' || c.title, 200));
      v_reward := jsonb_build_object('kind', 'credit', 'credits', v_n);
    else
      v_days := least(greatest(coalesce((c.reward ->> 'valid_days')::int, 7), 1), 365);
      v_until := now() + make_interval(days => v_days);
      insert into public.user_rewards (user_id, campaign_id, percent_off, amount_off, expires_at)
      values (p_user, c.id, nullif((c.reward ->> 'percent_off')::int, 0), nullif((c.reward ->> 'amount_off')::int, 0), v_until);
      v_reward := jsonb_build_object('kind', 'discount',
        'percentOff', nullif((c.reward ->> 'percent_off')::int, 0),
        'amountOff', nullif((c.reward ->> 'amount_off')::int, 0),
        'expiresAt', v_until);
    end if;
  end if;
  update public.popup_states set claimed_at = now(), won = v_won, reward = v_reward
   where campaign_id = p_campaign and user_id = p_user;
  return jsonb_build_object('won', v_won, 'reward', v_reward);
end $$;
revoke execute on function public.claim_scratch from public, anon, authenticated;

-- Uses one voucher for one gift (atomic: a voucher can never pay for two videos). Null = not usable any more.
create or replace function public.use_discount(p_user uuid, p_reward uuid, p_gift uuid) returns public.user_rewards
language sql security definer set search_path = '' as $$
  update public.user_rewards
     set used_at = now(), gift_id = p_gift
   where id = p_reward and user_id = p_user and used_at is null and expires_at > now()
  returning *;
$$;
revoke execute on function public.use_discount from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── admin list numbers
create or replace function public.admin_campaign_stats(p_ids uuid[])
returns table (campaign_id uuid, inbox integer, opened integer, seen integer, closed integer, scratched integer, won integer)
language sql stable security definer set search_path = '' as $$
  select c.id,
         (select count(*)::int from public.notifications n where n.campaign_id = c.id),
         (select count(*)::int from public.notifications n where n.campaign_id = c.id and n.read_at is not null),
         (select count(*)::int from public.popup_states s where s.campaign_id = c.id and s.seen_at is not null),
         (select count(*)::int from public.popup_states s where s.campaign_id = c.id and s.closed_at is not null),
         (select count(*)::int from public.popup_states s where s.campaign_id = c.id and s.claimed_at is not null),
         (select count(*)::int from public.popup_states s where s.campaign_id = c.id and s.won)
    from public.campaigns c
   where c.id = any (p_ids);
$$;
revoke execute on function public.admin_campaign_stats from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── sending starts from the database (like gifts)
-- A campaign due now (schedule_at empty or past) is sent at once; a scheduled one is picked up by the every-minute sweep.
create or replace function public.dispatch_campaign() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.status = 'scheduled' and (new.schedule_at is null or new.schedule_at <= now()) then
    perform public.call_backend('/internal/campaigns/' || new.id || '/send');
  end if;
  return new;
end $$;
create trigger campaigns_dispatch after insert on public.campaigns
  for each row execute function public.dispatch_campaign();
