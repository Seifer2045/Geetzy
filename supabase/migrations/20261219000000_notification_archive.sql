-- Notifications screen v2 (2026-12-03): swipe left on a notification → Archive or Delete; an "Archived" tab.
--
-- Both are soft: the row stays, so
--   * "Undo" after a delete is just clearing deleted_at;
--   * a retried pipeline step cannot bring back a deleted "Video ready" (gift_event inserts with ignore_duplicates on
--     dedupe_key, and the deleted row still holds that key);
--   * the admin's campaign numbers (admin_campaign_stats) still count it.

alter table public.notifications
  add column archived_at timestamptz,   -- in the Archived tab (archiving also marks it read)
  add column deleted_at  timestamptz;   -- hidden everywhere in the app

-- The two lists the app reads (Inbox / Archived), newest first, without deleted rows.
drop index if exists public.notifications_user_idx;
create index notifications_user_idx on public.notifications (user_id, created_at desc) where deleted_at is null;

-- The bell badge counts unread INBOX items only.
drop index if exists public.notifications_unread_idx;
create index notifications_unread_idx on public.notifications (user_id)
  where read_at is null and archived_at is null and deleted_at is null;
