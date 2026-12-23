-- Admin dashboard speed (2026-12-05). Run it in the Supabase SQL editor. Safe to run more than once.
-- The admin keeps working before it is applied (it falls back to slower reads), but lists and the user page are
-- much faster after it.

-- ─────────────────────────────────────────────────────────── 1) indexes for the admin's lists and the user page
-- A user's videos INCLUDING deleted ones (gifts_user_idx only covers videos that are not deleted, so the admin's user
-- page, which also shows deleted videos, could not use it and read the whole table).
create index if not exists gifts_user_all_idx on public.gifts (user_id, created_at desc, id desc);

-- Users list → "Blocked" filter, in the list's own order.
create index if not exists profiles_blocked_idx on public.profiles (created_at desc, id desc) where blocked_at is not null;

-- Overview → "Latest failures".
create index if not exists gifts_failed_idx on public.gifts (updated_at desc) where status = 'failed';

-- Notifications list (drafts are never listed), paged by (created_at, id).
create index if not exists campaigns_list_idx on public.campaigns (created_at desc, id desc) where status <> 'draft';

-- Video analyzer list, paged by (created_at, id).
create index if not exists video_analyses_list_idx on public.video_analyses (created_at desc, id desc);

-- User page tabs: phones and scratch-card rewards (the old indexes only cover active phones / unused rewards).
create index if not exists devices_user_all_idx on public.devices (user_id, last_seen_at desc);
create index if not exists user_rewards_user_idx on public.user_rewards (user_id, created_at desc);

-- ─────────────────────────────────────────────────────────── 2) the user page in ONE query
-- Everything the admin's user page counts, in one round trip (it was up to 5 reads + 500 AI rows summed in the browser).
create or replace function public.admin_user_summary(p_user_id uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'videos', (select jsonb_build_object(
                 'total',     count(*),
                 'active',    count(*) filter (where deleted_at is null),
                 'deleted',   count(*) filter (where deleted_at is not null),
                 'for_self',  count(*) filter (where for_self),
                 'templates', count(distinct template_id),
                 'first_at',  min(created_at),
                 'last_at',   max(created_at))
                 from public.gifts where user_id = p_user_id),
    'by_status', coalesce((select jsonb_object_agg(s.status, s.n)
                             from (select status::text as status, count(*) as n
                                     from public.gifts where user_id = p_user_id group by status) s), '{}'::jsonb),
    'payments', coalesce((select jsonb_object_agg(p.provider, jsonb_build_object('count', p.n, 'amount', p.amount))
                            from (select provider, count(*) as n, coalesce(sum(amount_inr), 0) as amount
                                    from public.payments where user_id = p_user_id and status = 'verified'
                                   group by provider) p), '{}'::jsonb),
    'song_drafts', (select count(*) from public.song_drafts where user_id = p_user_id),
    'ai', (select jsonb_build_object('calls', count(*), 'errors', count(*) filter (where not ok),
                                     'cost_usd', coalesce(sum(est_cost_usd), 0))
             from public.ai_requests where user_id = p_user_id),
    'devices', (select jsonb_build_object('active', count(*) filter (where disabled_at is null), 'total', count(*),
                                          'last_seen_at', max(last_seen_at))
                  from public.devices where user_id = p_user_id),
    'app_version', (select app_version from public.devices where user_id = p_user_id
                     order by last_seen_at desc limit 1),
    'notifications', (select jsonb_build_object('total', count(*), 'unread', count(*) filter (where read_at is null))
                        from public.notifications where user_id = p_user_id and deleted_at is null),
    'rewards', (select jsonb_build_object('total', count(*),
                                          'open', count(*) filter (where used_at is null and expires_at > now()),
                                          'used', count(*) filter (where used_at is not null))
                  from public.user_rewards where user_id = p_user_id),
    'grants', (select count(*) from public.credit_grants where user_id = p_user_id)
  );
$$;
revoke execute on function public.admin_user_summary(uuid) from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── 3) videos per user for one page of the Users list
create or replace function public.admin_user_video_counts(p_ids uuid[])
returns table (user_id uuid, videos integer, paid integer)
language sql stable security definer set search_path = '' as $$
  select g.user_id, count(*)::int, count(*) filter (where g.status = 'paid')::int
    from public.gifts g
   where g.user_id = any (p_ids)
   group by g.user_id;
$$;
revoke execute on function public.admin_user_video_counts(uuid[]) from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── 4) API keys page: usage per provider, counted in SQL
-- (the page used to download up to 20,000 ai_requests rows and add them up itself)
create or replace function public.admin_provider_usage(p_since timestamptz)
returns table (provider text, calls integer, errors integer, cost_usd numeric, avg_ms integer)
language sql stable security definer set search_path = '' as $$
  select coalesce(r.provider, 'unknown'), count(*)::int, count(*) filter (where not coalesce(r.ok, false))::int,
         coalesce(sum(r.est_cost_usd), 0)::numeric, avg(r.latency_ms)::int
    from public.ai_requests r
   where r.created_at >= p_since
   group by 1;
$$;
revoke execute on function public.admin_provider_usage(timestamptz) from public, anon, authenticated;
