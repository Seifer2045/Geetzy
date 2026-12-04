'use client';

import { DIRECTION_EXAMPLES, MAX_DIRECTION } from '@/lib/analyzer';

/** "Directions for Claude": free text that steers how Claude writes the Shotstack template (upload, Prepare and result screens). */
export function DirectionBox({ value, onChange, disabled, id = 'direction' }: {
  value: string; onChange: (v: string) => void; disabled?: boolean; id?: string;
}) {
  const add = (example: string) => {
    const next = value.trim() ? `${value.trim().replace(/[.,;]?$/, '.')} ${example}.` : `${example}.`;
    onChange(next.slice(0, MAX_DIRECTION));
  };
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <label className="label mb-0" htmlFor={id}>Directions for Claude (optional)</label>
        <span className={`text-[11px] ${value.length > MAX_DIRECTION * 0.9 ? 'text-gold' : 'text-ink-faint'}`}>{value.length}/{MAX_DIRECTION}</span>
      </div>
      <textarea
        id={id} value={value} onChange={(e) => onChange(e.target.value.slice(0, MAX_DIRECTION))} disabled={disabled}
        rows={3} className="input text-sm"
        placeholder="What should the Shotstack template do differently from the reference? Colours, fonts, number of photos, pace, mood…"
      />
      <div className="flex flex-wrap gap-1.5">
        {DIRECTION_EXAMPLES.map((ex) => (
          <button key={ex} type="button" disabled={disabled} onClick={() => add(ex)}
            className="rounded-full border border-line px-2.5 py-1 text-[11px] text-ink-muted hover:bg-white/10 disabled:opacity-50">
            + {ex}
          </button>
        ))}
      </div>
      <p className="text-[11px] text-ink-faint">
        Claude follows these where Shotstack allows. They win over the reference&apos;s look, but never break the template rules (placeholders, photo frames).
      </p>
    </div>
  );
}
