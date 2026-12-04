'use server';

import { randomUUID } from 'node:crypto';
import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { assertAdmin, audit } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import { ANALYZER_BUCKET, MAX_VIDEO_MB, MAX_VIDEO_SEC, VIDEO_TYPES, type AnalysisStatus, type AnalysisStage } from '@/lib/analyzer';

/** Step 1: a one-time signed URL, so the browser uploads the reference video straight to the private bucket. */
export async function createAnalysisUpload(
  ext: string, contentType: string, size: number,
): Promise<{ path: string; token: string } | { error: string }> {
  await assertAdmin();
  const e = ext.toLowerCase();
  if (!VIDEO_TYPES[e] || (contentType && contentType !== VIDEO_TYPES[e])) return { error: 'Use an MP4, MOV or WEBM video.' };
  if (size > MAX_VIDEO_MB * 1024 * 1024) return { error: `The video is too big (max ${MAX_VIDEO_MB} MB).` };
  const path = `uploads/${randomUUID()}.${e}`;
  const { data, error } = await db().storage.from(ANALYZER_BUCKET).createSignedUploadUrl(path);
  if (error || !data) {
    return { error: error?.message.includes('not found') ? 'Run the Supabase migration 20261202000000_video_analyzer.sql first.' : error?.message ?? 'Could not start the upload.' };
  }
  return { path, token: data.token };
}

const startSchema = z.object({
  path: z.string().regex(/^uploads\/[0-9a-f-]{36}\.(mp4|mov|webm)$/, 'Bad file path'),
  fileName: z.string().trim().max(200),
  size: z.number().int().min(1).max(MAX_VIDEO_MB * 1024 * 1024),
  duration: z.number().min(0.5).max(MAX_VIDEO_SEC + 0.5, `The video is longer than ${MAX_VIDEO_SEC} seconds. Trim it first.`),
  bpm: z.number().min(40).max(240).nullable(),
});

/** Step 2: the row. Its insert trigger asks the backend to start (measure → Grok designs → checker). */
export async function startAnalysis(input: z.input<typeof startSchema>): Promise<{ id: string } | { error: string }> {
  const admin = await assertAdmin();
  const parsed = startSchema.safeParse(input);
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? 'Invalid input' };
  const v = parsed.data;
  const { data, error } = await db().from('video_analyses').insert({
    created_by: admin.id, video_path: v.path, file_name: v.fileName || null, size_bytes: v.size,
    duration_sec: Math.round(v.duration * 100) / 100, bpm: v.bpm, status: 'queued', stage: 'analyze',
  }).select('id').single();
  if (error || !data) return { error: error?.message ?? 'Could not start the analysis.' };
  await audit(admin.id, 'analysis.start', { type: 'video_analysis', id: data.id }, { file: v.fileName, bpm: v.bpm });
  revalidatePath('/analyzer');
  return { id: data.id };
}

/** Polled every few seconds by the result page while the job runs. */
export async function getAnalysisStatus(id: string): Promise<{ status: AnalysisStatus; stage: AnalysisStage; error: string | null } | null> {
  await assertAdmin();
  const { data } = await db().from('video_analyses').select('status,stage,error').eq('id', id).maybeSingle();
  return data as { status: AnalysisStatus; stage: AnalysisStage; error: string | null } | null;
}

/** Retry after an error: finished steps are kept (no second measuring), the trigger starts the job again. */
export async function retryAnalysis(id: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const { data, error } = await db().from('video_analyses')
    .update({ status: 'queued', error: null }).eq('id', id).eq('status', 'error').select('id');
  if (error) return { error: error.message };
  if (!data?.length) return { error: 'It is not in an error state.' };
  await audit(admin.id, 'analysis.retry', { type: 'video_analysis', id });
  return { ok: true };
}

/** Design again from scratch with Grok (keeps the measurements, costs one more Grok call). */
export async function redesignAnalysis(id: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const { data, error } = await db().from('video_analyses')
    .update({ status: 'queued', stage: 'design', error: null }).eq('id', id).in('status', ['ready', 'error']).select('id');
  if (error) return { error: error.message };
  if (!data?.length) return { error: 'Wait until the current run has finished.' };
  await audit(admin.id, 'analysis.redesign', { type: 'video_analysis', id });
  return { ok: true };
}

export async function deleteAnalysis(id: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const { data: row } = await db().from('video_analyses').select('video_path,sheet_paths,status').eq('id', id).maybeSingle();
  if (!row) return { error: 'Not found.' };
  if (row.status === 'running') return { error: 'Wait until it has finished.' };
  const files = [row.video_path, ...((row.sheet_paths as string[] | null) ?? [])].filter(Boolean);
  if (files.length) await db().storage.from(ANALYZER_BUCKET).remove(files);
  const { error } = await db().from('video_analyses').delete().eq('id', id);
  if (error) return { error: error.message };
  await audit(admin.id, 'analysis.delete', { type: 'video_analysis', id });
  revalidatePath('/analyzer');
  return { ok: true };
}
