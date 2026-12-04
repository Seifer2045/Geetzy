-- Geetzy — free templates (2026-11-27). Safe to run twice.
-- custom_price_inr = 0 makes a template free: create_gift copies 0 into gifts.price_inr (coalesce(custom, tier)), and
-- /payments/verify unlocks the HD video of a 0-priced gift without a purchase (payments.provider 'free', amount 0).
-- The template still points at a price tier (the column is NOT NULL); the tier is ignored while custom_price_inr is 0.

alter table public.templates drop constraint if exists templates_custom_price_inr_check;
alter table public.templates add constraint templates_custom_price_inr_check
  check (custom_price_inr is null or custom_price_inr between 0 and 9999);
