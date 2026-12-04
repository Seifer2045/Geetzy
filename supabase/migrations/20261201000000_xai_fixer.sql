-- Geetzy — Grok (xAI) is back ONLY as the "Fix with AI" repairer for pasted video designs (2026-12-01)
-- Safe to run whether or not 20261130000000_remove_grok.sql already deleted the row.
insert into public.api_providers (provider, label, env_var) values
  ('xai', 'xAI Grok (JSON fixer)', 'XAI_API_KEY')
on conflict (provider) do update set label = excluded.label, env_var = excluded.env_var;
