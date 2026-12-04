'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useState, useTransition } from 'react';
import { generateSong, getStudioStatus } from '@/app/(dash)/templates/actions';
import { AudioCropper } from './AudioCropper';
import { Field } from './formKit';
import { PromptField } from './PromptField';

export type SongMode = 'ai' | 'fixed' | 'upload' | 'none';
/** "Same song for all": made by ElevenLabs ("Generate song") or a file the admin adds (e.g. a reference video's own audio). */
export type SongSource = 'generated' | 'file';

type Mode = { value: SongMode; emoji: string; label: string; hint: string; cost: string; ai: boolean };

export const SONG_MODES: Mode[] = [
  { value: 'ai', emoji: '✨', label: 'AI song', hint: 'A new song for every video', cost: 'AI · every video', ai: true },
  { value: 'fixed', emoji: '🎵', label: 'Same song for all', hint: 'One song (AI or your file), reused. Users may add their own', cost: 'AI once · or free', ai: true },
  { value: 'upload', emoji: '📤', label: 'User’s own song', hint: 'They upload a song', cost: 'Free', ai: false },
  { value: 'none', emoji: '🔇', label: 'No song', hint: 'Silent video', cost: 'Free', ai: false },
];

export const SONG_LABEL: Record<string, string> = {
  ai: 'AI song for every video', fixed: 'Same song for everyone', upload: 'The user’s own song', none: 'No song',
};

type How = { preview: string; app: string; cost: string };

/** "Same song for all" with the admin's own file: no ElevenLabs, no spoken name. */
const HOW_FILE: How = {
  preview: 'Uses your song file (the part you pick below).',
  app: 'Every video uses this song as it is (no voice says the name). Users can upload their own song instead.',
  cost: 'Free. No AI is used.',
};

const COPYRIGHT_NOTE = 'Only use audio you own or have the rights to. Film or label songs can get the app taken down.';

const HOW: Record<SongMode, How> = {
  ai: {
    preview: 'We make one sample song from your idea, with the sample name “Priya”.',
    app: 'Each user makes their own song on the song screen, with their names in it.',
    cost: 'One ElevenLabs song per video (plus one for the preview, cached).',
  },
  fixed: {
    preview: 'Uses the song you generate below.',
    app: 'Every video uses this song and a voice says the name over it. Users can upload their own song instead.',
    cost: 'One ElevenLabs song, once. Videos cost nothing extra.',
  },
  upload: {
    preview: 'Uses your sample song if you add one, otherwise it is silent.',
    app: 'Users upload a song and pick the part they want.',
    cost: 'Free. No AI is used.',
  },
  none: {
    preview: 'Silent.',
    app: 'The song step is skipped.',
    cost: 'Free.',
  },
};

const BUSY = ['queued', 'running'];
const STATUS: Record<string, { label: string; color: string }> = {
  none: { label: 'No song yet', color: 'text-ink-faint' },
  queued: { label: 'Starting…', color: 'text-gold' },
  running: { label: 'ElevenLabs is composing…', color: 'text-gold' },
  ready: { label: 'Ready', color: 'text-ok' },
  error: { label: 'Failed', color: 'text-danger' },
};

/** "Same song for all": generate the ONE shared song, listen to it, make a new one. Polls while ElevenLabs works. */
function SharedSong({
  id, prompt, instrumental, initialStatus, initialError, initialUrl,
}: {
  id?: string; prompt: string; instrumental: boolean; initialStatus: string; initialError: string | null; initialUrl: string | null;
}) {
  const router = useRouter();
  const [status, setStatus] = useState(initialStatus);
  const [error, setError] = useState(initialError ?? '');
  const [url, setUrl] = useState(initialUrl);
  const [pending, start] = useTransition();
  const busy = BUSY.includes(status);

  useEffect(() => {
    if (!id || !busy) return;
    const timer = setInterval(async () => {
      const next = await getStudioStatus(id);
      if (!next) return;
      setStatus(next.song_status);
      setError(next.song_error ?? '');
      if (!BUSY.includes(next.song_status)) {
        setUrl(next.song_url);
        router.refresh(); // a new song makes the old preview stale: the studio panel shows that
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [id, busy, router]);

  function generate() {
    if (!id) return;
    setError('');
    start(async () => {
      const res = await generateSong(id, prompt, instrumental);
      if (res.error) { setError(res.error); return; }
      setStatus('queued');
    });
  }

  const s = STATUS[status] ?? { label: status, color: 'text-ink-muted' };
  return (
    <div className="space-y-3 rounded-xl border border-line bg-black/20 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold">The shared song</span>
        <span className={`pill ${s.color}`} aria-live="polite">
          {busy && <span className="mr-1.5 inline-block h-2 w-2 animate-pulse rounded-full bg-gold" aria-hidden />}
          {s.label}
        </span>
      </div>
      {url && !busy && (
        <audio key={url} controls src={url} className="w-full" preload="none" />
      )}
      {error && <p className="text-sm text-danger" role="alert">{error}</p>}
      {id ? (
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className={url ? 'btn-glass' : 'btn-primary'} onClick={generate} disabled={pending || busy || !prompt.trim()}>
            {busy ? 'Making the song…' : url ? 'Make a new song' : 'Generate song'}
          </button>
          <span className="text-xs text-ink-faint">
            {prompt.trim() ? 'Uses the song idea above. Takes about a minute. The same idea reuses the saved song for free.' : 'Write the song idea first.'}
          </span>
        </div>
      ) : (
        <p className="text-sm text-ink-muted">Save the template first, then generate its song here.</p>
      )}
    </div>
  );
}

export function SongSection({
  id, mode, onMode, prompt, onPrompt, initialInstrumental, duration, samplePath, sampleUrl, sampleStart,
  songStatus, songError, sharedUrl, initialSource, fileLabel,
}: {
  id?: string; mode: SongMode; onMode: (m: SongMode) => void; prompt: string; onPrompt: (v: string) => void;
  initialInstrumental: boolean; duration: number; samplePath: string | null; sampleUrl: string | null; sampleStart: number;
  songStatus: string; songError: string | null; sharedUrl: string | null;
  initialSource: SongSource;
  /** Shown above the file when it came from somewhere special (e.g. "Original audio of the reference video"). */
  fileLabel?: string | null;
}) {
  const [instrumental, setInstrumental] = useState(initialInstrumental);
  const [source, setSource] = useState<SongSource>(initialSource);
  const fileSong = mode === 'fixed' && source === 'file';
  const how = fileSong ? HOW_FILE : HOW[mode];
  const usesPrompt = mode === 'ai' || (mode === 'fixed' && !fileSong);

  return (
    <div className="space-y-4">
      <div role="radiogroup" aria-label="Song type" className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        <input type="hidden" name="song_mode" value={mode} />
        <input type="hidden" name="song_source" value={mode === 'fixed' ? source : 'generated'} />
        {SONG_MODES.map((m) => {
          const on = m.value === mode;
          return (
            <button
              key={m.value} type="button" role="radio" aria-checked={on} onClick={() => onMode(m.value)}
              className={`flex min-h-[44px] flex-col items-start gap-1.5 rounded-xl border p-3 text-left transition-[background-color,border-color,transform] duration-150 ease-out active:scale-[0.97] ${
                on ? 'border-violet bg-violet/20' : 'border-line bg-white/[0.04] hover:bg-white/10'}`}
            >
              <span className="flex items-center gap-2 text-sm font-semibold"><span aria-hidden className="text-lg">{m.emoji}</span>{m.label}</span>
              <span className="text-xs leading-snug text-ink-muted">{m.hint}</span>
              <span className={`pill mt-auto ${m.ai ? 'border-gold/40 text-gold' : 'border-ok/40 text-ok'}`}>{m.cost}</span>
            </button>
          );
        })}
      </div>

      <div className="space-y-4 rounded-2xl border border-line bg-white/[0.03] p-4">
        <dl className="grid gap-2 text-sm sm:grid-cols-3">
          {([['🎬', 'Preview', how.preview], ['📱', 'In the app', how.app], ['💸', 'Cost', how.cost]] as const).map(([icon, title, text]) => (
            <div key={title} className="rounded-xl bg-white/[0.04] p-3">
              <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted"><span aria-hidden>{icon}</span>{title}</dt>
              <dd className="mt-1 text-ink-2">{text}</dd>
            </div>
          ))}
        </dl>

        {mode === 'fixed' && (
          <div role="radiogroup" aria-label="Where the shared song comes from" className="inline-flex rounded-xl border border-line bg-black/20 p-1">
            {([['generated', '✨ Generate with AI'], ['file', '📁 Use a song file']] as const).map(([value, label]) => (
              <button
                key={value} type="button" role="radio" aria-checked={source === value} onClick={() => setSource(value)}
                className={`min-h-[40px] rounded-lg px-3 text-sm font-semibold transition-[background-color,transform] duration-150 ease-out active:scale-[0.97] ${
                  source === value ? 'bg-violet/30 text-ink' : 'text-ink-muted hover:bg-white/10'}`}
              >
                {label}
              </button>
            ))}
          </div>
        )}

        {usesPrompt ? (
          <>
            {mode === 'ai' ? (
              <PromptField
                name="song_prompt" label="What should the song be like?" value={prompt} onChange={onPrompt}
                keys={['name', 'sender', 'fun_fact', 'occasion']}
                placeholder={'e.g. "Upbeat Bollywood dhol-pop birthday song for {name}. Sing {name}\'s name in the chorus and mention {fun_fact}. Cheerful, filmy, ends with a warm wish from {sender}."'}
                help="Tap a tag to add the user's details. They are filled in for each video."
              />
            ) : (
              <PromptField
                name="song_prompt" label="What should the song be like?" value={prompt} onChange={onPrompt} keys={[]}
                placeholder='e.g. "Upbeat Bollywood dhol-pop birthday song, cheerful and filmy, big chorus, warm ending."'
                help="No names here: everyone gets this song. A voice says the person's name over it in each video."
              />
            )}
            <label className="flex min-h-[44px] items-center gap-2 text-sm">
              <input type="checkbox" name="song_instrumental" checked={instrumental} onChange={(e) => setInstrumental(e.target.checked)} className="h-4 w-4" />
              Music only, no singing
            </label>
            {mode === 'fixed' && (
              <SharedSong id={id} prompt={prompt} instrumental={instrumental} initialStatus={songStatus} initialError={songError} initialUrl={sharedUrl} />
            )}
          </>
        ) : (
          // keep the idea when switching to a mode without one
          <>
            <input type="hidden" name="song_prompt" value={prompt} />
            {instrumental && <input type="hidden" name="song_instrumental" value="on" />}
          </>
        )}

        {(mode === 'upload' || fileSong) && (
          // one cropper for both modes, so switching between them keeps a fresh upload
          <Field
            label={fileSong ? (fileLabel ?? 'The shared song') : 'Sample song for the preview (optional)'}
            hint={fileSong
              ? `Every video plays this ${duration}-second part. Drag to pick it, or replace the file.`
              : `Only for the preview. Upload a song, then drag to pick the ${duration}-second part. Users bring their own song.`}
          >
            <AudioCropper windowSec={duration} initialPath={samplePath} initialUrl={sampleUrl} initialStart={sampleStart} />
            {fileSong && <p className="mt-2 text-xs text-gold">⚠ {COPYRIGHT_NOTE}</p>}
          </Field>
        )}
      </div>
    </div>
  );
}
