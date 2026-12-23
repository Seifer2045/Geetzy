// Small bar chart in plain HTML (no chart library → small bundle). Hover a bar for its day and value.
const dayLabel = (d: string) =>
  new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(`${d}T00:00:00Z`));

export function BarChart({ data, noun = 'videos' }: { data: { label: string; value: number }[]; noun?: string }) {
  if (data.length === 0) return <p className="text-sm text-ink-muted">No data yet.</p>;
  const max = Math.max(1, ...data.map((d) => d.value));
  const total = data.reduce((s, d) => s + d.value, 0);
  const ticks = [0, Math.floor((data.length - 1) / 2), data.length - 1];
  return (
    <figure className="space-y-2">
      <div className="flex items-baseline justify-between text-xs text-ink-muted">
        <span className="tabular-nums">{total.toLocaleString('en-IN')} {noun} in {data.length} days</span>
        <span className="tabular-nums">best day: {max.toLocaleString('en-IN')}</span>
      </div>
      <div className="flex h-40 items-end gap-[3px] border-b border-line" role="img" aria-label={`${noun} per day`}>
        {data.map((d) => (
          <div key={d.label} className="group relative flex h-full flex-1 items-end" title={`${dayLabel(d.label)}: ${d.value}`}>
            <div
              className={`w-full rounded-t-[3px] ${d.value ? 'bg-gradient-to-t from-violet to-pink group-hover:opacity-80' : 'bg-white/[0.06]'}`}
              style={{ height: d.value ? `${Math.max(3, (d.value / max) * 100)}%` : '2px' }}
            />
          </div>
        ))}
      </div>
      <div className="relative h-4 text-[11px] text-ink-faint">
        {ticks.map((i, k) => (
          <span key={k} className="absolute tabular-nums"
            style={k === 0 ? { left: 0 } : k === 2 ? { right: 0 } : { left: `${((i + 0.5) / data.length) * 100}%`, transform: 'translateX(-50%)' }}>
            {dayLabel(data[i].label)}
          </span>
        ))}
      </div>
    </figure>
  );
}
