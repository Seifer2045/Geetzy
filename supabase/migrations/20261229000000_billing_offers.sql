-- Prices and paywall texts from the admin (2026-12-28, ADR-020). Run it in the Supabase SQL editor. Safe to run more than once.
-- Needs 20261228000000_credits.sql.
--
-- One row = one published version. The newest row is what new users see. Prices of old rows are never changed, and every
-- subscription points at the row it was bought with, so subscribers keep their price and credits.
create table if not exists public.billing_offers (
  id              bigint generated always as identity primary key,
  trial_enabled   boolean not null default true,
  trial_inr       integer not null check (trial_inr between 1 and 5000),
  trial_credits   integer not null check (trial_credits > 0),
  trial_days      integer not null check (trial_days between 1 and 30),
  monthly_inr     integer not null check (monthly_inr between 1 and 15000),   -- above it UPI asks for a PIN every month
  monthly_credits integer not null check (monthly_credits > 0),
  video_credits   integer not null check (video_credits > 0),
  texts           jsonb not null,           -- {en|hi: {trial, monthly: {badge, title, subtitle}, benefits: [3]}}
  plan_id_test    text,                     -- Razorpay plan (test keys / live keys); made by the backend
  plan_id_live    text,
  created_by      uuid references public.profiles (id) on delete set null,
  created_at      timestamptz not null default now(),
  check (trial_inr < monthly_inr),
  check (trial_credits >= video_credits and monthly_credits >= video_credits)
);
alter table public.billing_offers enable row level security;

insert into public.billing_offers (trial_inr, trial_credits, trial_days, monthly_inr, monthly_credits, video_credits, texts)
select 49, 100, 7, 299, 600, 50, $json${"en": {"trial": {"badge": "WELCOME OFFER", "title": "Keep making songs they’ll never forget", "subtitle": "You’ve used your free video. Start with a trial."}, "monthly": {"badge": "{videos} VIDEOS A MONTH", "title": "A song video for every special day", "subtitle": "You need {cost} credits for one video."}, "benefits": ["HD videos without a watermark", "Every template, every song style", "Unused credits carry over"]}, "hi": {"trial": {"badge": "वेलकम ऑफ़र", "title": "यादगार गाने बनाते रहिए", "subtitle": "आपका फ़्री वीडियो बन चुका है। ट्रायल से शुरू करें।"}, "monthly": {"badge": "हर महीने {videos} वीडियो", "title": "हर ख़ास दिन के लिए एक गाना", "subtitle": "एक वीडियो में {cost} क्रेडिट लगते हैं।"}, "benefits": ["बिना वॉटरमार्क के HD वीडियो", "हर टेम्पलेट, हर तरह का गाना", "बचे हुए क्रेडिट जुड़ते रहते हैं"]}}$json$::jsonb
where not exists (select 1 from public.billing_offers);

alter table public.subscriptions add column if not exists offer_id bigint references public.billing_offers (id);
update public.subscriptions set offer_id = (select min(id) from public.billing_offers) where offer_id is null;

-- A "free video" prize = the credits one video costs today (was a fixed 50).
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
      perform public.grant_credits(p_user, 'scratch', v_n * (select video_credits from public.billing_offers order by id desc limit 1), null, 'scratch:' || p_campaign || ':' || p_user, left(c.title, 200));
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
