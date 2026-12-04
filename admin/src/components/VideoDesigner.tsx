'use client';

import { useEffect, useState, useTransition } from 'react';
import { fixMovie, listPresets, loadPreset, validateMovie } from '@/app/(dash)/templates/actions';
import type { PresetSummary } from '@/lib/backend';

/** Date placeholders: a design with any of them makes the app ask the user for their own date. */
const DATE_MARKER = /\{\{\s*(birth_day|birth_month|birth_date|date_year)\s*\}\}/;

export type DateKind = '' | 'birthday' | 'anniversary' | 'special';
const DATE_KINDS: { value: DateKind; label: string }[] = [
  { value: '', label: 'Automatic (from the category)' },
  { value: 'birthday', label: 'Birthday — “Their birthday”' },
  { value: 'anniversary', label: 'Anniversary — “Your anniversary date”' },
  { value: 'special', label: 'Special day — “The special date”' },
];

const PLACEHOLDERS: { code: string; what: string }[] = [
  { code: '{{photo_1}}', what: 'the user\'s photo 1 (as the "src" of an image asset; photo_2, photo_3 … for the next ones)' },
  { code: '{{name}}', what: 'who the gift is for (inside any text, or a text-to-speech asset)' },
  { code: '{{sender}}', what: 'who sends it' },
  { code: '{{fun_fact}}', what: 'the fun fact the user typed' },
  { code: '{{occasion}}', what: 'Birthday, Anniversary…' },
  { code: '{{birth_day}}', what: 'day number of the date, e.g. "1" (the app then asks the user for their date: birthday, anniversary…)' },
  { code: '{{birth_month}}', what: 'month of the date, e.g. "December"' },
  { code: '{{birth_date}}', what: 'day + month on one line, e.g. "1 December"' },
  { code: '{{date_year}}', what: 'year of the date, e.g. "2021" (the app then also asks for the year)' },
  { code: '{{audio}}', what: 'the song (as the "src" of an audio asset or the soundtrack; added automatically if you forget)' },
  { code: '{{background}}', what: 'this template\'s background picture (as the "src" of an image asset)' },
];

/**
 * The video design: Shotstack Edit JSON. Start from one of our starter templates, or design in Shotstack Studio and paste the JSON.
 * The backend swaps the placeholders (photos, names, song) for every video, reuses photos when the user added fewer than the
 * design shows, and adds the watermark on previews. The saved JSON is what every gift is rendered from.
 */
export function VideoDesigner({
  id, initialJson, photosMin, photosMax, onPhotos, initialDateKind = '',
}: {
  id?: string; initialJson: string; photosMin: number; photosMax: number; onPhotos: (min: number, max: number) => void;
  /** What the date in the video is (saved as templates.date_kind; '' = from the category). */
  initialDateKind?: DateKind;
}) {
  const [json, setJson] = useState(initialJson);
  const [dateKind, setDateKind] = useState<DateKind>(initialDateKind);
  const showsDate = DATE_MARKER.test(json);
  const showsYear = /\{\{\s*date_year\s*\}\}/.test(json);
  const [presets, setPresets] = useState<PresetSummary[]>([]);
  const [presetError, setPresetError] = useState('');
  const [picked, setPicked] = useState('');
  const [problems, setProblems] = useState<string[] | null>(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [copied, setCopied] = useState('');
  const [backup, setBackup] = useState<string | null>(null); // the admin's own text before Fix with AI, for Restore
  const [fixing, setFixing] = useState(false);
  const [pending, start] = useTransition();

  useEffect(() => {
    let alive = true;
    void listPresets().then((res) => {
      if (!alive) return;
      setPresets(res.presets);
      if (res.error) setPresetError(res.error);
    });
    return () => { alive = false; };
  }, []);

  const hasJson = json.trim().length > 0;

  function useStarter(pid: string) {
    if (hasJson && !window.confirm('Replace the current design with this starter template?')) return;
    setError(''); setMessage(''); setProblems(null); setPicked(pid);
    start(async () => {
      const res = await loadPreset(pid);
      if (res.error || !res.json) { setError(res.error ?? 'Could not load it.'); return; }
      setJson(res.json);
      if (res.photosMin && res.photosMax) onPhotos(res.photosMin, res.photosMax);
      setMessage(`"${res.name}" loaded (${res.photosMin}–${res.photosMax} photos). Press Save, then make the preview.`);
    });
  }

  async function fixWithAi() {
    const ask = 'Fix this JSON with AI (Claude)?\n\nClaude only repairs the problems; it does not redesign the video. It costs less than a cent. Nothing is saved until you press Save.';
    if (!window.confirm(ask)) return;
    setError(''); setMessage(''); setFixing(true);
    const before = json;
    try {
      const res = await fixMovie(json, photosMin, photosMax);
      if (res.error) { setError(res.error); return; }
      if (res.json && res.changed) {
        setBackup(before); setJson(res.json);
      }
      setProblems(res.errors);
      setMessage(res.note ?? '');
    } catch {
      setError('Fix with AI did not finish. Please try again.');
    } finally {
      setFixing(false);
    }
  }

  function validate() {
    setError(''); setMessage('');
    start(async () => {
      const res = await validateMovie(json, photosMin, photosMax);
      setProblems(res.errors);
    });
  }

  async function copy(code: string) {
    try { await navigator.clipboard.writeText(code); setCopied(code); setTimeout(() => setCopied(''), 1200); } catch { /* clipboard not available */ }
  }

  return (
    <div className="space-y-4 rounded-2xl border border-line bg-white/[0.03] p-3">
      <div className="space-y-2">
        <h3 className="text-sm font-semibold">Start from a starter template</h3>
        {presetError && <p className="text-xs text-danger">{presetError}</p>}
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {presets.map((p) => (
            <button
              type="button" key={p.id} onClick={() => useStarter(p.id)} disabled={pending} aria-pressed={picked === p.id}
              className={`card p-3 text-left text-xs transition ${picked === p.id ? 'border-violet bg-white/10' : 'hover:bg-white/10'}`}
            >
              <span className="block text-sm font-semibold text-ink">{p.name}</span>
              <span className="block text-ink-muted">{p.description}</span>
              <span className="mt-1 block text-ink-faint">{p.photos_min === p.photos_max ? `${p.photos_min} photos` : `${p.photos_min}–${p.photos_max} photos`}</span>
            </button>
          ))}
          {presets.length === 0 && !presetError && <p className="text-xs text-ink-faint">Loading starter templates…</p>}
        </div>
      </div>

      <div>
        <label className="label" htmlFor="movie_json">Design JSON (paste from Shotstack Studio, or edit a starter)</label>
        <textarea
          id="movie_json" name="movie_json" value={json} onChange={(e) => { setJson(e.target.value); setProblems(null); setMessage(''); setBackup(null); }}
          rows={json ? 18 : 6} spellCheck={false} className="input font-mono text-xs"
          placeholder={'Empty = the built-in simple design. Pick a starter above or paste your own JSON here.'}
        />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button type="button" className="btn-glass" disabled={pending || fixing || !hasJson} onClick={validate}>Validate</button>
          <button type="button" className="btn-primary" disabled={pending || fixing || !hasJson} onClick={() => void fixWithAi()}>
            {fixing ? 'Fixing with AI… (up to a minute)' : problems && problems.length ? 'Fix with AI' : 'Fix errors with AI'}
          </button>
          {backup !== null && (
            <button type="button" className="btn-glass" disabled={fixing} onClick={() => { setJson(backup); setBackup(null); setProblems(null); setMessage('Your own version is back.'); }}>
              Restore my version
            </button>
          )}
          {hasJson && <button type="button" className="btn-glass" onClick={() => { setJson(''); setProblems(null); setPicked(''); setMessage(''); }}>Use built-in design</button>}
          {problems && problems.length === 0 && <span className="text-xs text-ok">Looks good ✓ ({photosMin}–{photosMax} photos)</span>}
          {!id && <span className="text-xs text-ink-faint">Save the template to render a preview with the song.</span>}
        </div>
        {error && <p className="mt-2 text-xs text-danger" role="alert">{error}</p>}
        {message && <p className="mt-2 text-xs text-ok" role="status">{message}</p>}
        {/* the date the user picks in the app: only for designs that show one */}
        <input type="hidden" name="date_kind" value={showsDate ? dateKind : ''} />
        {showsDate && (
          <div className="mt-3 space-y-1.5 rounded-xl border border-gold/30 bg-gold/[0.06] p-3">
            <label className="label" htmlFor="date_kind">The date in this video is</label>
            <select id="date_kind" className="input" value={dateKind} onChange={(e) => setDateKind(e.target.value as DateKind)}>
              {DATE_KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
            </select>
            <p className="text-xs text-ink-muted">
              This design shows a date, so the app asks the user for theirs ({showsYear ? 'day, month and year' : 'day and month'}) with this
              wording. Automatic: Birthday and Anniversary categories use their own words, every other category says “The special date”.
            </p>
          </div>
        )}
        {problems && problems.length > 0 && (
          <div className="mt-2 space-y-1">
            <ul className="list-disc space-y-1 pl-5 text-xs text-danger">
              {problems.slice(0, 8).map((p, i) => <li key={i}>{p}</li>)}
            </ul>
            <p className="text-xs text-ink-faint">Press <b>Fix with AI</b> to have Claude repair these. It only repairs your JSON; it does not design the video.</p>
          </div>
        )}
        <p className="mt-2 text-xs text-ink-faint">Pasted JSON from Shotstack Studio with errors (for example merge fields like {'{{ NAME }}'})? Press <b>Fix errors with AI</b>: Claude repairs the problems and puts in our placeholders. Check the result, then Save.</p>
      </div>

      <details className="rounded-xl border border-line p-3 text-xs text-ink-muted">
        <summary className="cursor-pointer font-semibold text-ink">How to design it in Shotstack Studio (steps and placeholders)</summary>
        <ol className="mt-2 list-decimal space-y-1 pl-5">
          <li>Open <b>Shotstack Studio</b> (dashboard.shotstack.io → Studio) and make the video at <b>1080 × 1920</b> (9:16). Put texts on the top tracks, then decorations, then photos: the first track is drawn on top. Give every clip a start and a length in seconds.</li>
          <li>Where a user photo goes, add an image clip and set its <b>src</b> to <code>{'{{photo_1}}'}</code>, then <code>{'{{photo_2}}'}</code> and so on. Give it <b>fit: cover</b> and a width and height: that is the frame the photo is cut to, with the face kept in view. A photo in a box gets no zoom effect (a zoom grows the whole box).</li>
          <li>Where the name goes, write it in the text, for example <code>Happy Birthday {'{{name}}'}</code>. Use our placeholders, not Shotstack merge fields.</li>
          <li>Copy the JSON (Edit → JSON), paste it above, press <b>Validate</b>, then <b>Save</b> and make the preview. The preview plays the template with the song.</li>
        </ol>
        <p className="mt-2">If a user adds fewer photos than the design shows, their photos are used again in turn (photo 4 of 3 = photo 1). The whole design is stretched to the template length. Decorations: use shapes (rectangles, circles) with colour and opacity; Shotstack html does not draw CSS gradients. Not supported: merge fields and AI-generated assets (text-to-image, image-to-video).</p>
        <ul className="mt-2 space-y-1">
          {PLACEHOLDERS.map((p) => (
            <li key={p.code} className="flex flex-wrap items-center gap-2">
              <button type="button" className="rounded-md border border-line px-2 py-0.5 font-mono text-ink hover:bg-white/10" onClick={() => void copy(p.code)}>
                {copied === p.code ? 'copied ✓' : p.code}
              </button>
              <span>{p.what}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}
