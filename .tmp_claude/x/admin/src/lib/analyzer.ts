/** Video analyzer: shared limits and row types (used by the server actions, the pages and the client components). */

export const ANALYZER_BUCKET = 'reference-videos'; // PRIVATE bucket: reference videos + contact sheets
export const MAX_VIDEO_SEC = 30;
export const MAX_VIDEO_MB = 50;
export const VIDEO_TYPES: Record<string, string> = { mp4: 'video/mp4', mov: 'video/quicktime', webm: 'video/webm' };

export type AnalysisStatus = 'queued' | 'running' | 'ready' | 'error';
export type AnalysisStage = 'analyze' | 'design' | 'repair' | 'done';

export type MeasuredShot = {
  n: number; start: number; end: number; duration: number; enter: string; exit: string; fade_in: number; fade_out: number;
  pops: { t: number; t_in_shot: number; box: number[]; area_pct: number }[];
  motion: { kind: string; zoom_pct?: number }; qr_code: boolean; promo: boolean; qr_text?: string;
};

export type Measurements = {
  source: { width: number; height: number; fps: number; duration: number };
  content_box: { black_bars: boolean; fills_canvas: string };
  cover_frame_skipped: boolean;
  shots: MeasuredShot[];
  overlays: { box: number[]; colour: string }[];
  usable_duration: number;
};

export type Breakdown = {
  summary?: string; made_with?: string; music?: string;
  shots?: { n: number; start: number; end: number; what: string; how: string }[];
  text?: { text: string; font_guess?: string; where?: string; when?: string }[];
  left_out?: string[]; notes?: string[];
};

export type SuggestedForm = {
  name: string; description: string; style: string; song_prompt: string; photos_min: number; photos_max: number;
  duration_sec: number; song_mode: string; bpm: number | null;
};

export type AnalysisRow = {
  id: string; status: AnalysisStatus; stage: AnalysisStage; error: string | null; file_name: string | null;
  size_bytes: number | null; duration_sec: number | null; bpm: number | null; measurements: Measurements | null;
  breakdown: Breakdown | null; form: SuggestedForm | null; movie_json: unknown; validation_errors: string[];
  model: string | null; sheet_paths: string[]; video_path: string; created_at: string; updated_at: string;
};

export const STAGE_LABEL: Record<AnalysisStage, string> = {
  analyze: 'Measuring the video (cuts, fades, pop-ins, title)…',
  design: 'Grok is reading the frames and writing the template…',
  repair: 'Fixing the problems the checker found…',
  done: 'Done',
};
