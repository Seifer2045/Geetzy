'use client';

import { useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { createClient } from '@supabase/supabase-js';
import { createAnalysisUpload, startAnalysis } from '@/app/(dash)/analyzer/actions';
import { ANALYZER_BUCKET, MAX_SOURCE_SEC, MAX_VIDEO_MB, MAX_VIDEO_SEC, VIDEO_TYPES } from '@/lib/analyzer';
import { DirectionBox } from './DirectionBox';

type Step = 'idle' | 'checking' | 'uploading' | 'starting';

/** Reads the video's length in the browser (no upload needed to refuse a long one). */
function videoDuration(file: File): Promise<number> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const v = document.createElement('video');
    v.preload = 'metadata';
    v.onloadedmetadata = () => { URL.revokeObjectURL(url); resolve(v.duration); };
    v.onerror = () => { URL.revokeObjectURL(url); reject(new Error('This browser cannot read the video. Use an MP4 (H.264) file.')); };
    v.src = url;
  });
}

/**
 * Step 1 of the analyzer: upload the reference video. The admin then lands on the Prepare screen to choose the part
 * (max 30 s) and the 9:16 area.
 */
export function AnalyzerUpload() {
  return (
    <section className="card space-y-4 p-5">
      <div>
        <h2 className="text-lg font-bold">Upload a reference video</h2>
        <p className="mt-0.5 max-w-2xl text-sm text-ink-muted">
          A Reel, Short or VN / CapCut template you like (up to {MAX_SOURCE_SEC} s, {MAX_VIDEO_MB} MB). Next you choose the part to copy
          (max {MAX_VIDEO_SEC} s) and where the 9:16 video sits. Then the backend measures every cut, fade and pop-in, and Claude writes a
          Shotstack template with the same look. You can keep the video&apos;s own audio as the template&apos;s song (no AI song
          is made), or let the AI make a new one.
        </p>
      </div>
      <FileForm />
    </section>
  );
}

function FileForm() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [step, setStep] = useState<Step>('idle');
  const [error, setError] = useState('');
  const [direction, setDirection] = useState('');
  const busy = step !== 'idle';

  function pick(f: File | null) {
    setError('');
    if (!f) { setFile(null); return; }
    const ext = (f.name.split('.').pop() ?? '').toLowerCase();
    if (!VIDEO_TYPES[ext]) { setError('Use an MP4, MOV or WEBM video.'); setFile(null); return; }
    if (f.size > MAX_VIDEO_MB * 1024 * 1024) { setError(`The video is too big (max ${MAX_VIDEO_MB} MB).`); setFile(null); return; }
    setFile(f);
  }

  async function run() {
    if (!file) return;
    setError('');
    try {
      setStep('checking');
      const duration = await videoDuration(file);
      if (!(duration > 0.5)) throw new Error('Could not read the video length.');
      if (duration > MAX_SOURCE_SEC + 0.5) {
        throw new Error(`The video is ${duration.toFixed(1)} s long. The limit is ${MAX_SOURCE_SEC} s: cut it first.`);
      }

      setStep('uploading');
      const ext = (file.name.split('.').pop() ?? '').toLowerCase();
      const signed = await createAnalysisUpload(ext, VIDEO_TYPES[ext], file.size);
      if ('error' in signed) throw new Error(signed.error);
      const supabase = createClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!, {
        auth: { persistSession: false, autoRefreshToken: false },
      });
      const up = await supabase.storage.from(ANALYZER_BUCKET).uploadToSignedUrl(signed.path, signed.token, file, { contentType: VIDEO_TYPES[ext] });
      if (up.error) throw new Error(up.error.message);

      setStep('starting');
      const started = await startAnalysis({ path: signed.path, fileName: file.name, size: file.size, duration, direction });
      if ('error' in started) throw new Error(started.error);
      router.push(`/analyzer/${started.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.');
      setStep('idle');
    }
  }

  const label = { idle: 'Upload & prepare', checking: 'Checking…', uploading: 'Uploading…', starting: 'Opening…' }[step];

  return (
    <div className="space-y-3">
      <button
        type="button" disabled={busy} onClick={() => input.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); if (!busy) pick(e.dataTransfer.files?.[0] ?? null); }}
        className="flex min-h-[120px] w-full flex-col items-center justify-center gap-1 rounded-2xl border border-dashed border-lineStrong bg-white/[0.03] px-4 py-6 text-center transition hover:bg-white/[0.06] disabled:opacity-60"
      >
        <span className="text-sm font-semibold">{file ? file.name : 'Choose or drop a video'}</span>
        <span className="text-xs text-ink-muted">
          {file ? `${(file.size / 1024 / 1024).toFixed(1)} MB` : `MP4 works best (H.264) · max ${MAX_SOURCE_SEC} s, ${MAX_VIDEO_MB} MB`}
        </span>
      </button>
      <input
        ref={input} type="file" accept="video/mp4,video/quicktime,video/webm" className="hidden"
        onChange={(e) => pick(e.target.files?.[0] ?? null)}
      />
      <DirectionBox value={direction} onChange={setDirection} disabled={busy} id="upload-direction" />
      {error && <p className="text-sm text-danger" role="alert">{error}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn-primary" disabled={!file || busy} onClick={run}>{label}</button>
        <span className="text-xs text-ink-faint">Nothing is analysed yet: you choose the part and the area first.</span>
      </div>
    </div>
  );
}
