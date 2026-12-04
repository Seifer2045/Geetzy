'use server';

import { randomUUID } from 'node:crypto';
import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { assertAdmin, audit } from '@/lib/auth';
import { db } from '@/lib/supabase/admin';
import {
  ANALYZER_BUCKET, MAX_DIRECTION, MAX_SOURCE_SEC, MAX_VIDEO_MB, MAX_VIDEO_SEC, MIN_TRIM_SEC, VIDEO_TYPES, type AnalysisStatus, type AnalysisStage,
} from '@/lib/analyzer';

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

/** The admin's directions for Claude: one paragraph, capped (the backend cleans it again). */
const directionSchema = z.string().max(MAX_DIRECTION * 2).transform((t) => t.replace(/\s+/g, ' ').trim().slice(0, MAX_DIRECTION));

const startSchema = z.object({
  path: z.string().regex(/^uploads\/[0-9a-f-]{36}\.(mp4|mov|webm)$/, 'Bad file path'),
  fileName: z.string().trim().max(200),
  size: z.number().int().min(1).max(MAX_VIDEO_MB * 1024 * 1024),
  duration: z.number().min(0.5).max(MAX_SOURCE_SEC + 0.5, `The video is longer than ${MAX_SOURCE_SEC} seconds. Cut it first.`),
  direction: directionSchema.optional(),
});

/** Step 2 (upload): the row waits on the Prepare screen (trim + area). Nothing runs on the backend yet. */
export async function startAnalysis(input: z.input<typeof startSchema>): Promise<{ id: string } | { error: string }> {
  const admin = await assertAdmin();
  const parsed = startSchema.safeParse(input);
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? 'Invalid input' };
  const v = parsed.data;
  const duration = Math.round(v.duration * 100) / 100;
  const { data, error } = await db().from('video_analyses').insert({
    created_by: admin.id, video_path: v.path, file_name: v.fileName || null, size_bytes: v.size,
    duration_sec: duration, source_duration: duration, status: 'ready', stage: 'prepare', direction: v.direction ?? '',
  }).select('id').single();
  if (error || !data) return { error: missingColumns(error?.message) ?? error?.message ?? 'Could not save the video.' };
  await audit(admin.id, 'analysis.upload', { type: 'video_analysis', id: data.id }, { file: v.fileName });
  revalidatePath('/analyzer');
  return { id: data.id };
}

function missingColumns(message?: string): string | null {
  if (message && /audio_path/.test(message)) return 'Run the Supabase migration 20261213000000_original_audio.sql first.';
  if (message && /direction/.test(message)) return 'Run the Supabase migration 20261209000000_analyzer_direction.sql first.';
  return message && /source_duration|trim_|stage_check|column/.test(message)
    ? 'Run the Supabase migration 20261204000000_analyzer_link_trim.sql first.' : null;
}

const prepareSchema = z.object({
  trimStart: z.number().min(0),
  trimEnd: z.number().min(0),
  crop: z.tuple([z.number().int().min(0), z.number().int().min(0), z.number().int().min(16), z.number().int().min(16)]).nullable(),
  srcW: z.number().int().min(16),
  srcH: z.number().int().min(16),
  bpm: z.number().min(40).max(240).nullable(),
  direction: directionSchema.optional(),
  // the reference video's own sound of the chosen part, cut in the browser (template-media, public) = the template's song
  audioPath: z.string().regex(/^templates\/_incoming\/song-[0-9a-f-]{36}\.wav$/, 'Bad audio path').nullable().optional(),
});

/** "Analyze this part": save the trim + area (+ tempo of that part) and queue the measuring (the trigger starts it). */
export async function startPrepared(id: string, input: z.input<typeof prepareSchema>): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const parsed = prepareSchema.safeParse({ ...input, crop: input.crop?.map((v) => Math.round(v)) ?? null });
  if (!parsed.success) return { error: 'Bad trim or area.' };
  const v = parsed.data;
  const { data: row } = await db().from('video_analyses').select('stage,status,source_duration,duration_sec').eq('id', id).maybeSingle();
  if (!row) return { error: 'Not found.' };
  if (row.stage !== 'prepare' || row.status !== 'ready') return { error: 'It is not waiting for a trim any more.' };
  const total = Number(row.source_duration ?? row.duration_sec ?? 0) || Infinity;
  const start = Math.round(v.trimStart * 100) / 100;
  const end = Math.round(Math.min(v.trimEnd, total) * 100) / 100;
  const len = end - start;
  if (len < MIN_TRIM_SEC - 0.01) return { error: `Choose at least ${MIN_TRIM_SEC} second.` };
  if (len > MAX_VIDEO_SEC + 0.5) return { error: `Choose at most ${MAX_VIDEO_SEC} seconds.` };
  if (v.crop) {
    const [x, y, w, h] = v.crop;
    if (x + w > v.srcW || y + h > v.srcH || w * h < 0.05 * v.srcW * v.srcH) return { error: 'The area must be inside the video and not tiny.' };
  }
  const { data, error } = await db().from('video_analyses').update({
    trim_start: start, trim_end: end, duration_sec: Math.round(len * 100) / 100, crop: v.crop, bpm: v.bpm,
    audio_path: v.audioPath ?? null,
    ...(v.direction !== undefined ? { direction: v.direction } : {}),
    status: 'queued', stage: 'analyze', error: null,
  }).eq('id', id).eq('stage', 'prepare').eq('status', 'ready').select('id');
  if (error) return { error: missingColumns(error.message) ?? error.message };
  if (!data?.length) return { error: 'It is not waiting for a trim any more.' };
  await audit(admin.id, 'analysis.prepare', { type: 'video_analysis', id }, { trim: [start, end], crop: v.crop, bpm: v.bpm, original_audio: !!v.audioPath });
  revalidatePath('/analyzer');
  return { ok: true };
}

/** "Trim again": back to the Prepare screen. The results and their pictures are removed; the video stays. */
export async function retrimAnalysis(id: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const { data: row } = await db().from('video_analyses').select('status,stage,video_path,measurements,sheet_paths').eq('id', id).maybeSingle();
  if (!row) return { error: 'Not found.' };
  if (row.status === 'queued' || row.status === 'running') return { error: 'Wait until the current run has finished.' };
  if (!row.video_path) return { error: 'The video file is missing.' };
  const old = [...((row.sheet_paths as string[] | null) ?? [])];
  const frame = (row.measurements as { content_box?: { frame_image?: string } } | null)?.content_box?.frame_image;
  if (frame) old.push(frame);
  const { error } = await db().from('video_analyses').update({
    measurements: null, sheet_paths: [], breakdown: null, form: null, movie_json: null, validation_errors: [],
    status: 'ready', stage: 'prepare', error: null,
  }).eq('id', id);
  if (error) return { error: error.message };
  if (old.length) await db().storage.from(ANALYZER_BUCKET).remove(old);
  await audit(admin.id, 'analysis.retrim', { type: 'video_analysis', id });
  return { ok: true };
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

/** Design again from scratch with Claude (keeps the measurements, costs one more Claude call), with new directions if given. */
export async function redesignAnalysis(id: string, direction?: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const wish = direction === undefined ? undefined : directionSchema.safeParse(direction);
  if (wish && !wish.success) return { error: `Directions: max ${MAX_DIRECTION} characters.` };
  const { data, error } = await db().from('video_analyses')
    .update({ status: 'queued', stage: 'design', error: null, ...(wish ? { direction: wish.data } : {}) })
    .eq('id', id).in('status', ['ready', 'error']).select('id');
  if (error) return { error: missingColumns(error.message) ?? error.message };
  if (!data?.length) return { error: 'Wait until the current run has finished.' };
  await audit(admin.id, 'analysis.redesign', { type: 'video_analysis', id }, wish ? { direction: wish.data } : undefined);
  return { ok: true };
}

/** Save the directions without running Claude (used before a later "Design again" or "Analyze this part"). */
export async function setDirection(id: string, direction: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const wish = directionSchema.safeParse(direction);
  if (!wish.success) return { error: `Directions: max ${MAX_DIRECTION} characters.` };
  const { error } = await db().from('video_analyses').update({ direction: wish.data }).eq('id', id);
  if (error) return { error: missingColumns(error.message) ?? error.message };
  await audit(admin.id, 'analysis.direction', { type: 'video_analysis', id });
  return { ok: true };
}

/** The detected area is right: go on to Claude (it was paused because the detector was not sure). */
export async function confirmCrop(id: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const { data, error } = await db().from('video_analyses')
    .update({ status: 'queued', stage: 'design', error: null }).eq('id', id).eq('stage', 'crop').eq('status', 'ready').select('id');
  if (error) return { error: error.message };
  if (!data?.length) return { error: 'It is not waiting for the area any more.' };
  await audit(admin.id, 'analysis.confirm_area', { type: 'video_analysis', id });
  return { ok: true };
}

const boxSchema = z.tuple([z.number().int().min(0), z.number().int().min(0), z.number().int().min(16), z.number().int().min(16)]);

/** The admin moved the area: measure again inside it (free), then Claude designs (one call). Old pictures are removed. */
export async function recropAnalysis(id: string, box: number[]): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const parsed = boxSchema.safeParse(box.map((v) => Math.round(v)));
  if (!parsed.success) return { error: 'Bad area.' };
  const [x, y, w, h] = parsed.data;
  const { data: row } = await db().from('video_analyses').select('status,measurements,sheet_paths').eq('id', id).maybeSingle();
  if (!row) return { error: 'Not found.' };
  if (row.status === 'queued' || row.status === 'running') return { error: 'Wait until the current run has finished.' };
  const src = (row.measurements as { source?: { width: number; height: number } } | null)?.source;
  if (src && (x + w > src.width || y + h > src.height || w * h < 0.05 * src.width * src.height)) {
    return { error: 'The area must be inside the video and not tiny.' };
  }
  const old = [...((row.sheet_paths as string[] | null) ?? [])];
  const frame = (row.measurements as { content_box?: { frame_image?: string } } | null)?.content_box?.frame_image;
  if (frame) old.push(frame);
  const { error } = await db().from('video_analyses').update({
    crop: [x, y, w, h], measurements: null, sheet_paths: [], breakdown: null, form: null, movie_json: null,
    validation_errors: [], status: 'queued', stage: 'analyze', error: null,
  }).eq('id', id);
  if (error) return { error: error.message };
  if (old.length) await db().storage.from(ANALYZER_BUCKET).remove(old);
  await audit(admin.id, 'analysis.set_area', { type: 'video_analysis', id }, { box: [x, y, w, h] });
  return { ok: true };
}

export async function deleteAnalysis(id: string): Promise<{ ok?: boolean; error?: string }> {
  const admin = await assertAdmin();
  const { data: row } = await db().from('video_analyses').select('video_path,sheet_paths,status,measurements').eq('id', id).maybeSingle();
  if (!row) return { error: 'Not found.' };
  if (row.status === 'running') return { error: 'Wait until it has finished.' };
  const frame = (row.measurements as { content_box?: { frame_image?: string } } | null)?.content_box?.frame_image;
  const files = [row.video_path, ...((row.sheet_paths as string[] | null) ?? []), frame].filter((f): f is string => !!f);
  if (files.length) await db().storage.from(ANALYZER_BUCKET).remove(files);
  const { error } = await db().from('video_analyses').delete().eq('id', id);
  if (error) return { error: error.message };
  await audit(admin.id, 'analysis.delete', { type: 'video_analysis', id });
  revalidatePath('/analyzer');
  return { ok: true };
}
