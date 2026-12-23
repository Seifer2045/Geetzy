'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { assertAdmin, audit } from '@/lib/auth';
import { sendTestPush } from '@/lib/backend';
import { VERSION_RE, istToIso } from '@/lib/notifications';
import { db } from '@/lib/supabase/admin';

export type CampaignState = { ok?: boolean; error?: string; message?: string; id?: string };

const version = z.string().trim().regex(VERSION_RE, 'Versions look like 1.3.0').optional();
const localTime = z.string().regex(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/, 'Pick a date and time');

const schema = z
  .object({
    kind: z.enum(['push', 'popup']),
    popup_type: z.enum(['scratch', 'update', 'info']).optional(),
    title: z.string().trim().min(1, 'Write a title').max(65, 'Title: max 65 letters'),
    body: z.string().trim().max(180, 'Message: max 180 letters').default(''),
    image_path: z.string().regex(/^notifications\/[0-9a-f-]{36}\.(jpg|jpeg|png|webp)$/, 'Bad picture').optional(),
    cta_label: z.string().trim().max(24, 'Button: max 24 letters').optional(),
    cta_route: z.string().max(200).regex(/^\/[A-Za-z0-9_\-/?=&.]*$/, 'Bad screen').optional(),
    audience_type: z.enum(['all', 'user', 'segment']),
    user_id: z.string().uuid().optional(),
    segment: z.enum(['new_7d', 'never_paid', 'unpaid_preview']).optional(),
    min_version: version,
    max_version: version,
    also_push: z.boolean(),
    when: z.enum(['now', 'later']),
    schedule_at: localTime.optional(),
    ends_at: localTime.optional(),
    // scratch card
    reward_kind: z.enum(['credit', 'discount']).optional(),
    credits: z.coerce.number().int().min(1).max(10).optional(),
    discount_mode: z.enum(['percent', 'amount']).optional(),
    percent_off: z.coerce.number().int().min(1, 'Discount: 1–100%').max(100, 'Discount: 1–100%').optional(),
    amount_off: z.coerce.number().int().min(1, 'Discount: ₹1–₹1000').max(1000, 'Discount: ₹1–₹1000').optional(),
    valid_days: z.coerce.number().int().min(1).max(90).optional(),
    win_chance: z.coerce.number().int().min(1, 'Win chance: 1–100%').max(100, 'Win chance: 1–100%').optional(),
    // update the app
    update_min_version: version,
    force: z.boolean(),
    store_url: z.string().trim().url('Store link must be a full https:// link').optional(),
    confirm: z.string().optional(),
  })
  .superRefine((v, ctx) => {
    const add = (message: string) => ctx.addIssue({ code: z.ZodIssueCode.custom, message });
    if (v.kind === 'popup' && !v.popup_type) add('Pick the kind of pop-up');
    if (v.audience_type === 'user' && !v.user_id) add('Pick the user to send it to');
    if (v.audience_type === 'segment' && !v.segment) add('Pick a group of users');
    if (v.when === 'later' && !v.schedule_at) add('Pick when to send it');
    if (v.cta_label && !v.cta_route) add('Pick the screen the button opens');
    if (v.kind === 'popup' && v.popup_type === 'scratch') {
      if (!v.reward_kind) add('Pick the prize');
      if (v.reward_kind === 'discount' && v.discount_mode === 'percent' && !v.percent_off) add('Enter the % off');
      if (v.reward_kind === 'discount' && v.discount_mode === 'amount' && !v.amount_off) add('Enter the ₹ off');
    }
    if (v.kind === 'popup' && v.popup_type === 'update' && !v.update_min_version) add('Enter the version users must have (e.g. 1.3.0)');
    const pushes = v.kind === 'push' || v.also_push;
    if (pushes && v.audience_type === 'all' && v.confirm?.trim().toUpperCase() !== 'SEND') add('Type SEND to confirm a push to all users');
  });

const opt = (v: FormDataEntryValue | null) => {
  const s = typeof v === 'string' ? v.trim() : '';
  return s ? s : undefined;
};

function parse(form: FormData) {
  return schema.safeParse({
    kind: form.get('kind'),
    popup_type: opt(form.get('popup_type')),
    title: form.get('title') ?? '',
    body: form.get('body') ?? '',
    image_path: opt(form.get('image_path')),
    cta_label: opt(form.get('cta_label')),
    cta_route: opt(form.get('cta_route')),
    audience_type: form.get('audience_type'),
    user_id: opt(form.get('user_id')),
    segment: opt(form.get('segment')),
    min_version: opt(form.get('min_version')),
    max_version: opt(form.get('max_version')),
    also_push: form.get('also_push') === 'on',
    when: form.get('when') ?? 'now',
    schedule_at: opt(form.get('schedule_at')),
    ends_at: opt(form.get('ends_at')),
    reward_kind: opt(form.get('reward_kind')),
    credits: opt(form.get('credits')),
    discount_mode: opt(form.get('discount_mode')),
    percent_off: opt(form.get('percent_off')),
    amount_off: opt(form.get('amount_off')),
    valid_days: opt(form.get('valid_days')),
    win_chance: opt(form.get('win_chance')),
    update_min_version: opt(form.get('update_min_version')),
    force: form.get('force') === 'on',
    store_url: opt(form.get('store_url')),
    confirm: opt(form.get('confirm')),
  });
}

type Parsed = z.infer<typeof schema>;

function toRow(v: Parsed) {
  const popup = v.kind === 'popup';
  const audience: Record<string, string> = { type: v.audience_type };
  if (v.audience_type === 'user' && v.user_id) audience.user_id = v.user_id;
  if (v.audience_type === 'segment' && v.segment) audience.segment = v.segment;
  if (v.min_version) audience.min_version = v.min_version;
  if (v.max_version) audience.max_version = v.max_version;
  const scratch = popup && v.popup_type === 'scratch';
  const update = popup && v.popup_type === 'update';
  return {
    kind: v.kind,
    popup_type: popup ? v.popup_type : null,
    title: v.title,
    body: v.body,
    image_path: v.image_path ?? null,
    cta_label: v.cta_label ?? null,
    cta_route: v.cta_route ?? null,
    audience,
    also_push: popup && v.also_push,
    reward: scratch
      ? v.reward_kind === 'credit'
        ? { kind: 'credit', credits: v.credits ?? 1, win_chance: v.win_chance ?? 100 }
        : {
            kind: 'discount',
            ...(v.discount_mode === 'amount' ? { amount_off: v.amount_off } : { percent_off: v.percent_off }),
            valid_days: v.valid_days ?? 7,
            win_chance: v.win_chance ?? 100,
          }
      : null,
    update_cfg: update ? { force: v.force, min_version: v.update_min_version, ...(v.store_url ? { store_url: v.store_url } : {}) } : null,
    schedule_at: v.when === 'later' && v.schedule_at ? istToIso(v.schedule_at) : null,
    ends_at: popup && v.ends_at ? istToIso(v.ends_at) : null,
  };
}

/** Send now (the insert trigger starts the backend) or schedule (the every-minute sweep sends it when due). */
export async function createCampaign(_prev: CampaignState, form: FormData): Promise<CampaignState> {
  const admin = await assertAdmin();
  const parsed = parse(form);
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? 'Please check the form' };
  const row = toRow(parsed.data);
  if (row.schedule_at && new Date(row.schedule_at).getTime() < Date.now() - 60_000) return { error: 'That time has passed. Pick a later one.' };
  if (row.ends_at && new Date(row.ends_at).getTime() <= Date.now()) return { error: 'The end time has passed.' };
  const { data, error } = await db().from('campaigns').insert({ ...row, status: 'scheduled', created_by: admin.id }).select('id').single();
  if (error) return { error: error.message };
  await audit(admin.id, 'campaign.create', { type: 'campaign', id: data.id }, { kind: row.kind, popup_type: row.popup_type, title: row.title, audience: row.audience });
  revalidatePath('/notifications');
  return { ok: true, id: data.id, message: row.schedule_at ? 'Scheduled.' : 'Sending now.' };
}

/**
 * "Send test to me": the push as users will see it, to the admin's own phone (the app signed in with the same Google
 * account). Uses a draft row that is removed right after.
 */
export async function sendTestToMe(form: FormData): Promise<CampaignState> {
  const admin = await assertAdmin();
  form.set('audience_type', 'user');
  form.set('user_id', admin.id);
  form.set('when', 'now');
  const parsed = parse(form);
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? 'Please check the form' };
  const row = toRow(parsed.data);
  const { data, error } = await db().from('campaigns').insert({ ...row, status: 'draft', created_by: admin.id }).select('id').single();
  if (error) return { error: error.message };
  try {
    const res = await sendTestPush(data.id, admin.id);
    if (res.errors.length && !res.sent) return { error: res.errors[0] };
    if (!res.devices) return { error: `No phone found for ${admin.email}. Sign in to the app with this account and allow notifications.` };
    return { ok: true, message: `Sent to ${res.sent} of ${res.devices} phone${res.devices > 1 ? 's' : ''}.` };
  } finally {
    await db().from('campaigns').delete().eq('id', data.id).eq('status', 'draft');
  }
}

export async function cancelCampaign(id: string): Promise<CampaignState> {
  const admin = await assertAdmin();
  if (!z.string().uuid().safeParse(id).success) return { error: 'Unknown notification.' };
  const { data, error } = await db().from('campaigns').update({ status: 'cancelled' }).eq('id', id).eq('status', 'scheduled').select('id');
  if (error) return { error: error.message };
  if (!data?.length) return { error: 'It has already started sending.' };
  await audit(admin.id, 'campaign.cancel', { type: 'campaign', id });
  revalidatePath('/notifications');
  return { ok: true };
}

/** A live pop-up stops showing (users who already closed or scratched it keep their result). */
export async function endPopup(id: string): Promise<CampaignState> {
  const admin = await assertAdmin();
  if (!z.string().uuid().safeParse(id).success) return { error: 'Unknown notification.' };
  const { error } = await db().from('campaigns').update({ ends_at: new Date().toISOString() }).eq('id', id).eq('kind', 'popup');
  if (error) return { error: error.message };
  await audit(admin.id, 'campaign.end', { type: 'campaign', id });
  revalidatePath('/notifications');
  return { ok: true };
}

export type UserHit = { id: string; email: string | null; full_name: string | null };

/** The "One user" picker: search by email, name or phone. */
export async function searchUsers(q: string): Promise<UserHit[]> {
  await assertAdmin();
  const s = q.trim().replace(/[%,()*\\]/g, '').slice(0, 60);
  if (s.length < 2) return [];
  const { data } = await db().from('profiles').select('id,email,full_name')
    .or(`email.ilike.%${s}%,full_name.ilike.%${s}%,phone.ilike.%${s}%`).order('created_at', { ascending: false }).limit(8);
  return (data ?? []) as UserHit[];
}
