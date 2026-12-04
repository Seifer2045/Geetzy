'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { assertAdmin, audit } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { TAG_TONES } from '@/lib/tags';

export type TagState = { ok?: boolean; error?: string };

const schema = z.object({
  id: z.string().uuid().optional(),
  name: z.string().trim().min(1, 'Give the tag a name').max(20, 'Max 20 letters'),
  emoji: z.string().trim().max(8).default(''),
  tone: z.enum(TAG_TONES),
  is_active: z.boolean(),
});

function refresh() {
  revalidatePath('/tags');
  revalidatePath('/home-screen');
}

export async function saveTag(_prev: TagState, form: FormData): Promise<TagState> {
  const admin = await assertAdmin();
  const parsed = schema.safeParse({
    id: form.get('id') || undefined,
    name: form.get('name'),
    emoji: form.get('emoji') ?? '',
    tone: form.get('tone'),
    is_active: form.get('is_active') === 'on',
  });
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? 'Invalid input' };
  const { id, ...fields } = parsed.data;

  if (id) {
    const { error } = await db().from('template_tags').update(fields).eq('id', id);
    if (error) return { error: error.code === '23505' ? 'A tag with that name already exists.' : error.message };
    await audit(admin.id, 'tag.update', { type: 'tag', id }, fields);
  } else {
    const { data: last } = await db().from('template_tags').select('sort_order').order('sort_order', { ascending: false }).limit(1);
    const sort_order = (last?.[0]?.sort_order ?? 0) + 10;
    const { data, error } = await db().from('template_tags').insert({ ...fields, sort_order }).select('id').single();
    if (error) return { error: error.code === '23505' ? 'A tag with that name already exists.' : error.message };
    await audit(admin.id, 'tag.create', { type: 'tag', id: data.id }, fields);
  }
  refresh();
  return { ok: true };
}

export async function reorderTags(ids: string[]): Promise<TagState> {
  const admin = await assertAdmin();
  if (!z.array(z.string().uuid()).max(100).safeParse(ids).success) return { error: 'Bad order.' };
  const { error } = await db().rpc('admin_reorder', { p_table: 'template_tags', p_ids: ids });
  if (error) return { error: error.message };
  await audit(admin.id, 'tag.reorder', { type: 'tag' }, { count: ids.length });
  refresh();
  return { ok: true };
}

/** Templates on the Home list keep their place; they just lose this badge (on delete set null). */
export async function deleteTag(_prev: TagState, form: FormData): Promise<TagState> {
  const admin = await assertAdmin();
  const id = z.string().uuid().safeParse(form.get('id'));
  if (!id.success) return { error: 'Bad id.' };
  const { error } = await db().from('template_tags').delete().eq('id', id.data);
  if (error) return { error: error.message };
  await audit(admin.id, 'tag.delete', { type: 'tag', id: id.data });
  refresh();
  return { ok: true };
}
