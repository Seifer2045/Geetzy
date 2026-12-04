'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { assertAdmin, audit } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';

export type HomeState = { ok?: boolean; error?: string };

const templateId = z.string().trim().min(1).max(40);
const uuid = z.string().uuid();

function refresh() {
  revalidatePath('/home-screen');
  revalidatePath('/tags');
}

/** Puts a template at the END of the Home list. */
export async function addToHome(id: string): Promise<HomeState> {
  const admin = await assertAdmin();
  const tid = templateId.safeParse(id);
  if (!tid.success) return { error: 'Bad template id.' };
  const { data: last } = await db().from('home_templates').select('sort_order').order('sort_order', { ascending: false }).limit(1);
  const sort_order = (last?.[0]?.sort_order ?? 0) + 10;
  const { error } = await db().from('home_templates').insert({ template_id: tid.data, sort_order });
  if (error) return { error: error.code === '23505' ? 'Already on the Home screen.' : error.message };
  await audit(admin.id, 'home.add', { type: 'template', id: tid.data });
  refresh();
  return { ok: true };
}

export async function removeFromHome(id: string): Promise<HomeState> {
  const admin = await assertAdmin();
  const hid = uuid.safeParse(id);
  if (!hid.success) return { error: 'Bad id.' };
  const { error } = await db().from('home_templates').delete().eq('id', hid.data);
  if (error) return { error: error.message };
  await audit(admin.id, 'home.remove', { type: 'home_template', id: hid.data });
  refresh();
  return { ok: true };
}

/** One tag per template on Home; null = no badge. */
export async function setHomeTag(id: string, tagId: string | null): Promise<HomeState> {
  const admin = await assertAdmin();
  const hid = uuid.safeParse(id);
  const tag = uuid.nullable().safeParse(tagId);
  if (!hid.success || !tag.success) return { error: 'Bad id.' };
  const { error } = await db().from('home_templates').update({ tag_id: tag.data }).eq('id', hid.data);
  if (error) return { error: error.message };
  await audit(admin.id, 'home.tag', { type: 'home_template', id: hid.data }, { tag_id: tag.data });
  refresh();
  return { ok: true };
}

export async function reorderHome(ids: string[]): Promise<HomeState> {
  const admin = await assertAdmin();
  if (!z.array(uuid).max(200).safeParse(ids).success) return { error: 'Bad order.' };
  const { error } = await db().rpc('admin_reorder', { p_table: 'home_templates', p_ids: ids });
  if (error) return { error: error.message };
  await audit(admin.id, 'home.reorder', { type: 'home_template' }, { count: ids.length });
  revalidatePath('/home-screen');
  return { ok: true };
}
