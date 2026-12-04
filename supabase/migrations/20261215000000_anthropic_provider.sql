-- AI for the admin ("Fix with AI" + video analyzer) moves from xAI Grok to Anthropic Claude (cheapest model, Haiku 5.5).
-- The admin's API keys page lists providers from this table: swap the Grok row for Anthropic.
insert into public.api_providers (provider, label, env_var)
values ('anthropic', 'Anthropic Claude (Fix with AI, video analyzer)', 'ANTHROPIC_API_KEY')
on conflict (provider) do nothing;

delete from public.api_providers where provider = 'xai';
