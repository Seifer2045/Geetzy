-- Cron savings (2026-12-05).
-- 1) Daily stats: no hourly cron any more. The admin Overview refreshes them when it is opened (cached 60 s there,
--    plus a Refresh button): admin_refresh_stats().
-- 2) Sweep: still every minute, but it only calls the backend when there is work (sweep_due()). Idle = one cheap SQL
--    check inside Postgres, no HTTP call, no Vercel function. With work the backend is called exactly as before.
-- 3) cron.job_run_details cleanup (the every-minute job writes ~1,440 rows a day).

-- ─────────────────────────────────────────────────────────── 1) daily stats on demand
select cron.unschedule(jobid) from cron.job where jobname = 'geetzy-daily-stats';

-- Same result as before; the date filters can now use the created_at indexes (no cast of every row).
create or replace function public.refresh_daily_stats(p_from date) returns void
language sql security definer set search_path = '' as $$
  with
  since as (select (p_from::timestamp at time zone 'Asia/Kolkata') as ts),
  u as (select (created_at at time zone 'Asia/Kolkata')::date as day, count(*) as n
          from public.profiles, since where created_at >= since.ts group by 1),
  g as (select (created_at at time zone 'Asia/Kolkata')::date as day, count(*) as n,
               count(*) filter (where status = 'failed') as failed
          from public.gifts, since where created_at >= since.ts group by 1),
  p as (select (created_at at time zone 'Asia/Kolkata')::date as day, count(*) as n,
               coalesce(sum(amount_inr) filter (where provider <> 'credit'), 0) as rev
          from public.payments, since where status = 'verified' and created_at >= since.ts group by 1),
  a as (select (created_at at time zone 'Asia/Kolkata')::date as day, sum(est_cost_usd) as cost
          from public.ai_requests, since where created_at >= since.ts group by 1),
  days as (select day from u union select day from g union select day from p union select day from a)
  insert into public.daily_stats (day, new_users, gifts, paid, failed, revenue_inr, ai_cost_usd)
  select d.day, coalesce(u.n, 0), coalesce(g.n, 0), coalesce(p.n, 0), coalesce(g.failed, 0),
         coalesce(p.rev, 0), coalesce(a.cost, 0)
  from days d
  left join u using (day) left join g using (day) left join p using (day) left join a using (day)
  on conflict (day) do update set
    new_users = excluded.new_users, gifts = excluded.gifts, paid = excluded.paid,
    failed = excluded.failed, revenue_inr = excluded.revenue_inr, ai_cost_usd = excluded.ai_cost_usd;
$$;
revoke execute on function public.refresh_daily_stats from public, anon, authenticated;

-- Called by the admin Overview. Starts one day before the last stored day, so days when nobody opened the admin are
-- filled in too (and late changes to yesterday, e.g. a gift that failed after midnight, are counted).
create or replace function public.admin_refresh_stats() returns void
language sql security definer set search_path = '' as $$
  select public.refresh_daily_stats(coalesce((select max(day) from public.daily_stats) - 1, date '2000-01-01'));
$$;
revoke execute on function public.admin_refresh_stats from public, anon, authenticated;

-- ─────────────────────────────────────────────────────────── 2) sweep only when there is work
-- Mirrors every step of the backend sweep with the SAME time limits. Each limit is tagged with the Python constant it
-- copies; backend/tests/test_sweep_due.py checks they stay equal. Change both together.
create or replace function public.sweep_due() returns boolean
language sql stable set search_path = '' as $$
  select
    -- pipeline.sweep 1) gifts stuck mid-step
    exists (select 1 from public.gifts
             where status in ('writing_lyrics', 'composing') and deleted_at is null
               and updated_at < now() - interval '6 minutes')                       -- pipeline.STUCK_AFTER
    -- 2) queued gifts nobody picked up
    or exists (select 1 from public.gifts
                where status = 'queued' and deleted_at is null
                  and updated_at < now() - interval '60 seconds')                    -- pipeline.RETRY_AFTER
    -- 3) renders whose callback never came
    or exists (select 1 from public.render_jobs
                where status in ('pending', 'running')
                  and created_at < now() - interval '3 minutes')                     -- pipeline.POLL_RENDER_AFTER
    -- 4) paid gifts without HD, no HD render running, fewer than 3 failed HD tries
    or exists (select 1 from public.gifts g
                where g.status = 'paid' and g.hd_path is null
                  and not exists (select 1 from public.render_jobs j
                                   where j.gift_id = g.id and j.kind = 'hd' and j.status in ('pending', 'running'))
                  and (select count(*) from public.render_jobs j
                        where j.gift_id = g.id and j.kind = 'hd' and j.status = 'error') < 3)  -- pipeline.MAX_ATTEMPTS
    -- notify.send_due: campaigns due now or still sending
    or exists (select 1 from public.campaigns
                where status in ('scheduled', 'sending') and (schedule_at is null or schedule_at <= now()))
    -- studio.sweep_templates: queued jobs nobody started, jobs stuck running
    or exists (select 1 from public.templates
                where (art_status = 'queued' or preview_status = 'queued' or song_status = 'queued')
                  and updated_at < now() - interval '2 minutes')                     -- studio.REDISPATCH_AFTER
    or exists (select 1 from public.templates
                where (art_status = 'running' or preview_status = 'running' or song_status = 'running')
                  and updated_at < now() - interval '6 minutes')                     -- studio.STUCK_AFTER
    -- analyzer.sweep
    or exists (select 1 from public.video_analyses
                where status = 'queued' and updated_at < now() - interval '2 minutes')  -- analyzer.REDISPATCH_AFTER
    or exists (select 1 from public.video_analyses
                where status = 'running' and updated_at < now() - interval '7 minutes'); -- analyzer.STUCK_AFTER
$$;
revoke execute on function public.sweep_due from public, anon, authenticated;

-- Same name = pg_cron replaces the old job.
select cron.schedule('geetzy-sweep', '* * * * *', $$ select public.call_backend('/internal/sweep') where public.sweep_due() $$);

-- ─────────────────────────────────────────────────────────── 3) keep the cron history small
select cron.schedule('geetzy-cron-cleanup', '17 3 * * *',
  $$ delete from cron.job_run_details where end_time < now() - interval '3 days' $$);
