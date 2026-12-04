/** Video analyzer: shared limits and row types (used by the server actions, the pages and the client components). */

export const ANALYZER_BUCKET = 'reference-videos'; // PRIVATE bucket: reference videos + contact sheets
export const MAX_VIDEO_SEC = 30;   // the part that is analysed (chosen on the Prepare screen)
export const MAX_SOURCE_SEC = 60;  // the whole uploaded file
export const MIN_TRIM_SEC = 1;
export const MAX_VIDEO_MB = 100;
export const VIDEO_TYPES: Record<string, string> = { mp4: 'video/mp4', mov: 'video/quicktime', webm: 'video/webm' };

export type AnalysisStatus = 'queued' | 'running' | 'ready' | 'error';
export type AnalysisStage = 'prepare' | 'analyze' | 'crop' | 'design' | 'repair' | 'done';

export type MeasuredShot = {
  n: number; start: number; end: number; duration: number; enter: string; exit: string; fade_in: number; fade_out: number;
  pops: { t: number; t_in_shot: number; box: number[]; area_pct: number }[];
  motion: { kind: string; zoom_pct?: number }; qr_code: boolean; promo: boolean; qr_text?: string;
};

/** Where the real video sits in the uploaded file (backend app/reverse/frame.py), in source pixels. */
export type ContentBox = {
  x: number; y: number; w: number; h: number; black_bars: boolean; fills_canvas: string;
  method?: 'full' | 'bars' | 'blurred' | 'edges' | 'manual'; confidence?: number; inner_aspect?: number; source_aspect?: number;
  frame_image?: string; // one uncropped frame in the private bucket, for the area editor (never sent to Claude)
};

export const AREA_METHOD: Record<string, string> = {
  full: 'whole frame', bars: 'bars on the sides', blurred: 'blurred sides', edges: 'clear borders', manual: 'set by you',
};
export const AREA_SURE = 0.6; // same as frame.SURE on the backend: below this the job waits for the admin

export type Measurements = {
  source: { width: number; height: number; fps: number; duration: number };
  trim?: { start: number; end: number } | null; // the part that was measured (times in shots start at 0 there)
  content_box: ContentBox;
  cover_frame_skipped: boolean;
  shots: MeasuredShot[];
  overlays: { box: number[]; colour: string }[];
  usable_duration: number;
};

export type Breakdown = {
  summary?: string; made_with?: string; music?: string; directions_followed?: string;
  shots?: { n: number; start: number; end: number; what: string; how: string }[];
  text?: { text: string; font_guess?: string; where?: string; when?: string }[];
  left_out?: string[]; notes?: string[];
};

export type SuggestedForm = {
  name: string; description: string; style: string; song_prompt: string; photos_min: number; photos_max: number;
  duration_sec: number; song_mode: string; bpm: number | null; movie_format?: string;
};

export type AnalysisRow = {
  id: string; status: AnalysisStatus; stage: AnalysisStage; error: string | null; file_name: string | null;
  size_bytes: number | null; duration_sec: number | null; bpm: number | null; measurements: Measurements | null;
  breakdown: Breakdown | null; form: SuggestedForm | null; movie_json: unknown; validation_errors: string[];
  model: string | null; sheet_paths: string[]; crop: number[] | null; video_path: string | null; created_at: string; updated_at: string;
  source_duration: number | null; trim_start: number | null; trim_end: number | null;
  direction: string; // the admin's directions for Claude ('' = none)
  audio_path: string | null; // the video's own sound of the chosen part (template-media) = the template's song; null = AI song
};

/** 12.4 -> "0:12.4" */
export function clock(sec: number): string {
  const s = Math.max(0, sec);
  const m = Math.floor(s / 60);
  return `${m}:${(s - m * 60).toFixed(1).padStart(4, '0')}`;
}

export const STAGE_LABEL: Record<AnalysisStage, string> = {
  prepare: 'Choose the part and the video area',
  analyze: 'Measuring the video (picture area, cuts, fades, pop-ins, title)…',
  crop: 'Check the video area',
  design: 'Claude is reading the frames and writing the Shotstack template…',
  repair: 'Fixing the problems the checker found…',
  done: 'Done',
};

export const MAX_DIRECTION = 1000; // same as reverse/design.py MAX_DIRECTION
export const DIRECTION_EXAMPLES = [
  'Make the title gold and elegant',
  'Use 5 photos: a grid first, then each one full screen',
  'Slower, softer transitions',
  'Write the name in a script font',
];

type Clip = { asset?: { type?: string; src?: string }; start?: unknown; length?: unknown };
type ShotstackJson = { timeline: { tracks: { clips?: Clip[] }[]; fonts?: { src?: string }[] } };

/** Claude's result is Shotstack Edit JSON (made after the switch). Older results are JSON2Video ("scenes"). */
export function isShotstack(movie: unknown): movie is ShotstackJson {
  const tl = (movie as { timeline?: { tracks?: unknown } } | null)?.timeline;
  return !!tl && Array.isArray(tl.tracks);
}

/** Facts shown on the result page: tracks, clips, photo slots, length, Google fonts. */
export function templateStats(movie: ShotstackJson) {
  const clips = movie.timeline.tracks.flatMap((t) => (Array.isArray(t.clips) ? t.clips : []));
  const photos = new Set<string>();
  let end = 0;
  for (const c of clips) {
    const src = c.asset?.src ?? '';
    const m = /^\{\{\s*photo_(\d+)\s*\}\}$/.exec(src);
    if (c.asset?.type === 'image' && m) photos.add(m[1]);
    if (typeof c.start === 'number' && typeof c.length === 'number') end = Math.max(end, c.start + c.length);
  }
  const fonts = (movie.timeline.fonts ?? [])
    .map((f) => decodeURIComponent((f.src ?? '').split('/').pop() ?? '').replace(/\[.*\]|-\w+(?=\.ttf)|\.ttf$/g, '').replace(/([a-z])([A-Z])/g, '$1 $2'))
    .filter(Boolean);
  return { tracks: movie.timeline.tracks.length, clips: clips.length, photos: photos.size, length: Math.round(end * 10) / 10, fonts };
}
