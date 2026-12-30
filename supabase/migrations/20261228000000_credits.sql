-- Credits + Razorpay plan (2026-12-28, ADR-019). Run it in the Supabase SQL editor. Safe to run more than once.
--
--   1 video = 50 credits · first video free (once per account) · ₹49 trial = 100 credits / 7 days, then ₹299 a month = 600.
--   The wallet has two pots: plan_credits (end with the paid period) and bonus_credits (admin / scratch card, never end).
--   Plan credits are used first. Every change is one credit_ledger row; `ref` is unique, so nothing is given or taken twice.
--
-- The app only reaches this through the backend (secret key): RLS is on and there are no client policies.
-- Builds without credits (the Play test) keep calling create_gift and are not affected.

-- ─────────────────────────────────────────────────────────── 1) tables
create table if not exists public.credit_wallets (
  user_id            uuid primary key references public.profiles (id) on delete cascade,
  plan_credits       integer not null default 0 check (plan_credits >= 0),
  plan_expires_at    timestamptz,
  bonus_credits      integer not null default 0 check (bonus_credits >= 0),
  free_video_used_at timestamptz,
  trial_used_at      timestamptz,
  created_at         timestamptz not null default now()
);
alter table public.credit_wallets enable row level security;

create table if not exists public.credit_ledger (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references public.profiles (id) on delete cascade,
  kind       text not null check (kind in ('trial', 'monthly', 'admin', 'scratch', 'video', 'free_video', 'returned', 'expired', 'cleared')),
  delta      integer not null,              -- + given, - used; 0 for the free video
  gift_id    uuid references public.gifts (id) on delete set null,
  note       text,
  ref        text unique,                   -- pay:<razorpay id> | gift:<id> | refund:<id>
  created_at timestamptz not null default now()
);
create index if not exists credit_ledger_user_idx on public.credit_ledger (user_id, id desc);
alter table public.credit_ledger enable row level security;

-- user_id becomes null when the account is deleted: the payment records stay (tax / dispute records).
create table if not exists public.subscriptions (
  id                       uuid primary key default gen_random_uuid(),
  user_id                  uuid references public.profiles (id) on delete set null,
  razorpay_subscription_id text unique,     -- null only while it is being created
  kind                     text not null check (kind in ('trial', 'monthly')),
  -- 'creating' is ours; the rest are Razorpay's states
  status                   text not null default 'creating',
  start_at                 timestamptz,     -- first ₹299 charge of a trial
  current_end              timestamptz,     -- end of the paid month
  cancel_at_end            boolean not null default false,
  is_test                  boolean not null default true,
  synced_at                timestamptz,
  created_at               timestamptz not null default now()
);
create index if not exists subscriptions_user_idx on public.subscriptions (user_id, created_at desc);
-- One payable or running plan per user: two taps can never set up two autopays.
create unique index if not exists subscriptions_one_live_idx on public.subscriptions (user_id)
  where status in ('creating', 'created', 'authenticated', 'active', 'pending');
alter table public.subscriptions enable row level security;

create table if not exists public.billing_payments (
  id                  uuid primary key default gen_random_uuid(),
  razorpay_payment_id text not null unique,
  subscription_id     uuid references public.subscriptions (id) on delete set null,
  user_id             uuid references public.profiles (id) on delete set null,
  kind                text not null check (kind in ('trial', 'monthly')),
  amount_inr          integer not null check (amount_inr > 0),
  credits             integer not null check (credits > 0),
  method              text,
  is_test             boolean not null default true,
  created_at          timestamptz not null default now()
);
create index if not exists billing_payments_user_idx on public.billing_payments (user_id, created_at desc);
create index if not exists billing_payments_created_idx on public.billing_payments (created_at desc);
alter table public.billing_payments enable row level security;

-- Webhooks that were handled (for support; the money path is idempotent by payment id, not by this table).
create table if not exists public.billing_events (
  event_id   text primary key,
  event      text not null,
  razorpay_subscription_id text,
  created_at timestamptz not null default now()
);
alter table public.billing_events enable row level security;

alter table public.gifts
  add column if not exists charge_kind   text check (charge_kind in ('free', 'credits', 'unlimited')),  -- null = not prepaid
  add column if not exists charged_plan  integer not null default 0,
  add column if not exists charged_bonus integer not null default 0,
  add column if not exists refunded_at   timestamptz,
  add column if not exists request_id    uuid;   -- the app's create-flow id: a retry gets the same gift, never a second charge
create unique index if not exists gifts_request_idx on public.gifts (user_id, request_id) where request_id is not null;

-- ─────────────────────────────────────────────────────────── 2) wallet functions
-- Locks the user's wallet (made on first use) and drops plan credits whose time is over. Every change goes through it,
-- so two requests at the same moment run one after the other.
create or replace function public.lock_wallet(p_user uuid) returns public.credit_wallets
language plpgsql security definer set search_path = '' as $$
declare
  w public.credit_wallets;
begin
  insert into public.credit_wallets (user_id) values (p_user) on conflict (user_id) do nothing;
  select * into w from public.credit_wallets where user_id = p_user for update;
  if w.plan_credits > 0 and w.plan_expires_at is not null and w.plan_expires_at <= now() then
    insert into public.credit_ledger (user_id, kind, delta) values (p_user, 'expired', -w.plan_credits);
    update public.credit_wallets set plan_credits = 0 where user_id = p_user returning * into w;
  end if;
  return w;
end $$;
revoke execute on function public.lock_wallet(uuid) from public, anon, authenticated;

-- What the user can spend right now (read only).
create or replace function public.wallet_summary(p_user uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'plan_credits', case when w.plan_expires_at is null or w.plan_expires_at > now() then coalesce(w.plan_credits, 0) else 0 end,
    'plan_expires_at', w.plan_expires_at,
    'bonus_credits', coalesce(w.bonus_credits, 0),
    'free_video', w.free_video_used_at is null,
    'trial_available', w.trial_used_at is null,
    'unlimited', coalesce(p.unlimited_until > now(), false))
  from public.profiles p left join public.credit_wallets w on w.user_id = p.id
  where p.id = p_user;
$$;
revoke execute on function public.wallet_summary(uuid) from public, anon, authenticated;

-- Gives credits once per ref. p_expires null = bonus credits (never end). Returns false when the ref was already used.
create or replace function public.grant_credits(
  p_user uuid, p_kind text, p_amount integer, p_expires timestamptz default null, p_ref text default null, p_note text default null
) returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_id bigint;
begin
  if p_amount is null or p_amount <= 0 or p_amount > 1000000 then
    raise exception 'bad_amount';
  end if;
  perform public.lock_wallet(p_user);
  insert into public.credit_ledger (user_id, kind, delta, ref, note)
  values (p_user, p_kind, p_amount, p_ref, nullif(p_note, '')) on conflict (ref) do nothing returning id into v_id;
  if v_id is null then
    return false;
  end if;
  if p_expires is null then
    update public.credit_wallets set bonus_credits = bonus_credits + p_amount where user_id = p_user;
  else
    update public.credit_wallets
       set plan_credits = plan_credits + p_amount, plan_expires_at = greatest(plan_expires_at, p_expires)
     where user_id = p_user;
  end if;
  return true;
end $$;
revoke execute on function public.grant_credits(uuid, text, integer, timestamptz, text, text) from public, anon, authenticated;

-- A captured Razorpay payment: the record and its credits together, once per payment id.
create or replace function public.record_plan_payment(
  p_payment_id text, p_subscription uuid, p_user uuid, p_kind text, p_amount_inr integer, p_credits integer,
  p_expires timestamptz, p_method text, p_is_test boolean
) returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_id uuid;
begin
  insert into public.billing_payments (razorpay_payment_id, subscription_id, user_id, kind, amount_inr, credits, method, is_test)
  values (p_payment_id, p_subscription, p_user, p_kind, p_amount_inr, p_credits, p_method, p_is_test)
  on conflict (razorpay_payment_id) do nothing returning id into v_id;
  if v_id is null then
    return false;
  end if;
  perform public.grant_credits(p_user, p_kind, p_credits, p_expires, 'pay:' || p_payment_id);
  if p_kind = 'trial' then
    update public.credit_wallets set trial_used_at = coalesce(trial_used_at, now()) where user_id = p_user;
  end if;
  return true;
end $$;
revoke execute on function public.record_plan_payment(text, uuid, uuid, text, integer, integer, timestamptz, text, boolean)
  from public, anon, authenticated;

-- create_gift + the payment for it, in one transaction: no credits taken without a gift, no gift without payment.
-- Order: Unlimited, then the free first video, then plan credits, then bonus credits.
create or replace function public.create_gift_charged(
  p_cost integer,
  p_request_id uuid,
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
language plpgsql security definer set search_path = '' as $$
declare
  w       public.credit_wallets;
  g       public.gifts;
  v_kind  text;
  v_plan  integer := 0;
  v_bonus integer := 0;
begin
  if p_cost is null or p_cost <= 0 then
    raise exception 'bad_cost';
  end if;
  w := public.lock_wallet(p_user_id);
  if p_request_id is not null then
    select * into g from public.gifts where user_id = p_user_id and request_id = p_request_id;
    if found then
      return g;  -- the same request again (double tap, lost connection)
    end if;
  end if;

  if exists (select 1 from public.profiles where id = p_user_id and unlimited_until > now()) then
    v_kind := 'unlimited';
  elsif w.free_video_used_at is null then
    v_kind := 'free';
  elsif w.plan_credits + w.bonus_credits >= p_cost then
    v_kind := 'credits';
    v_plan := least(w.plan_credits, p_cost);
    v_bonus := p_cost - v_plan;
  else
    raise exception 'insufficient_credits';
  end if;

  g := public.create_gift(
    p_user_id => p_user_id, p_template_id => p_template_id, p_recipient_name => p_recipient_name,
    p_sender_name => p_sender_name, p_fun_fact => p_fun_fact, p_photo_paths => p_photo_paths, p_song => p_song,
    p_birth_day => p_birth_day, p_birth_month => p_birth_month, p_birth_year => p_birth_year, p_for_self => p_for_self);
  update public.gifts
     set charge_kind = v_kind, charged_plan = v_plan, charged_bonus = v_bonus, request_id = p_request_id
   where id = g.id returning * into g;

  if v_kind = 'free' then
    update public.credit_wallets set free_video_used_at = now() where user_id = p_user_id;
    insert into public.credit_ledger (user_id, kind, delta, gift_id, ref) values (p_user_id, 'free_video', 0, g.id, 'gift:' || g.id);
  elsif v_kind = 'credits' then
    update public.credit_wallets
       set plan_credits = plan_credits - v_plan, bonus_credits = bonus_credits - v_bonus where user_id = p_user_id;
    insert into public.credit_ledger (user_id, kind, delta, gift_id, ref) values (p_user_id, 'video', -p_cost, g.id, 'gift:' || g.id);
  end if;
  return g;
end $$;
revoke execute on function public.create_gift_charged(integer, uuid, uuid, text, text, text, text, text[], jsonb, smallint, smallint, smallint, boolean)
  from public, anon, authenticated;

-- A video that failed for good gives back what it took, whichever code path marked it failed. Once per gift.
create or replace function public.return_gift_charge() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  w public.credit_wallets;
  v_plan_open boolean;
begin
  w := public.lock_wallet(new.user_id);
  if new.charge_kind = 'free' then
    update public.credit_wallets set free_video_used_at = null where user_id = new.user_id;
    insert into public.credit_ledger (user_id, kind, delta, gift_id, ref)
    values (new.user_id, 'returned', 0, new.id, 'refund:' || new.id) on conflict (ref) do nothing;
  elsif new.charge_kind = 'credits' then
    -- Plan time over meanwhile: give the credits back as bonus, or they would vanish at once.
    v_plan_open := w.plan_expires_at is null or w.plan_expires_at > now();
    update public.credit_wallets
       set plan_credits  = plan_credits  + case when v_plan_open then new.charged_plan else 0 end,
           bonus_credits = bonus_credits + new.charged_bonus + case when v_plan_open then 0 else new.charged_plan end
     where user_id = new.user_id;
    insert into public.credit_ledger (user_id, kind, delta, gift_id, ref)
    values (new.user_id, 'returned', new.charged_plan + new.charged_bonus, new.id, 'refund:' || new.id) on conflict (ref) do nothing;
  end if;
  new.refunded_at := now();
  return new;
end $$;
revoke execute on function public.return_gift_charge() from public, anon, authenticated;

drop trigger if exists gifts_return_charge on public.gifts;
create trigger gifts_return_charge before update of status on public.gifts
  for each row when (new.status = 'failed' and old.status is distinct from new.status
                     and new.charge_kind is not null and new.refunded_at is null)
  execute function public.return_gift_charge();

-- ─────────────────────────────────────────────────────────── 3) old rewards → wallet
-- Decision 2026-12-28: old free videos and rupee vouchers are removed; everyone starts with one free video.
-- The old values are kept in backup tables. "Unlimited" grants stay.
create table if not exists public.backup_free_credits_20261228 as
  select id as user_id, free_credits, now() as saved_at from public.profiles where free_credits > 0;
alter table public.backup_free_credits_20261228 enable row level security;
create table if not exists public.backup_user_rewards_20261228 as
  select r.*, now() as saved_at from public.user_rewards r where r.used_at is null and r.expires_at > now();
alter table public.backup_user_rewards_20261228 enable row level security;
update public.profiles set free_credits = 0 where free_credits > 0;
update public.user_rewards set expires_at = now() where used_at is null and expires_at > now();

-- Admin grant: 'credits' now means wallet credits that never end (50 = one video). 'unlimited' is unchanged.
create or replace function public.admin_grant(
  p_user_id uuid, p_admin_id uuid, p_kind text, p_amount integer, p_note text
) returns public.profiles
language plpgsql security definer set search_path = '' as $$
declare
  v_profile public.profiles;
  v_until   timestamptz;
begin
  if p_amount is null or p_amount <= 0 or p_amount > 100000 then
    raise exception 'bad_amount';
  end if;
  select * into v_profile from public.profiles where id = p_user_id;
  if not found then
    raise exception 'user_not_found';
  end if;
  if p_kind = 'credits' then
    perform public.grant_credits(p_user_id, 'admin', p_amount, null, null, p_note);
  elsif p_kind = 'unlimited' then
    update public.profiles
       set unlimited_until = greatest(coalesce(unlimited_until, now()), now()) + make_interval(days => p_amount)
     where id = p_user_id returning * into v_profile;
    v_until := v_profile.unlimited_until;
  else
    raise exception 'bad_kind';
  end if;
  insert into public.credit_grants (user_id, admin_id, kind, amount, expires_at, note)
  values (p_user_id, p_admin_id, p_kind, p_amount, v_until, nullif(p_note, ''));
  return v_profile;
end $$;
revoke execute on function public.admin_grant(uuid, uuid, text, integer, text) from public, anon, authenticated;

-- Admin "Clear all credits": both pots to 0, with a ledger row. Does not touch a running plan.
create or replace function public.admin_clear_credits(p_user uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare
  w public.credit_wallets;
begin
  w := public.lock_wallet(p_user);
  if w.plan_credits + w.bonus_credits > 0 then
    insert into public.credit_ledger (user_id, kind, delta) values (p_user, 'cleared', -(w.plan_credits + w.bonus_credits));
  end if;
  update public.credit_wallets set plan_credits = 0, bonus_credits = 0 where user_id = p_user;
  update public.profiles set unlimited_until = null, free_credits = 0 where id = p_user;
end $$;
revoke execute on function public.admin_clear_credits(uuid) from public, anon, authenticated;

-- Scratch card: a "free video" prize is now 50 wallet credits per video. The reply keeps its old shape (credits = videos),
-- so installed apps still show "1 free HD video". Discounts are no longer offered in the admin; an old card with one still works.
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
      perform public.grant_credits(p_user, 'scratch', v_n * 50, null, 'scratch:' || p_campaign || ':' || p_user, left(c.title, 200));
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
revoke execute on function public.claim_scratch(uuid, uuid) from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── 4) admin numbers
create or replace function public.admin_billing_stats() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'trials',       (select count(*) from public.subscriptions where status = 'authenticated'),
    'subscribers',  (select count(*) from public.subscriptions where status in ('active', 'pending')),
    'revenue_live', (select coalesce(sum(amount_inr), 0) from public.billing_payments where not is_test),
    'revenue_test', (select coalesce(sum(amount_inr), 0) from public.billing_payments where is_test));
$$;
revoke execute on function public.admin_billing_stats() from public, anon, authenticated;
