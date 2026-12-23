/** Grey placeholders shown at once while a page's data loads (loading.tsx and <Suspense> fallbacks). */

export function SkelTitle({ w = 'w-48' }: { w?: string }) {
  return <div className={`skel h-8 ${w}`} aria-hidden />;
}

export function SkelCards({ n = 4, className = 'grid grid-cols-2 gap-3 lg:grid-cols-4' }: { n?: number; className?: string }) {
  return (
    <div className={className} aria-hidden>
      {Array.from({ length: n }).map((_, i) => (
        <div key={i} className="card space-y-2 p-4">
          <div className="skel h-3 w-24" />
          <div className="skel h-7 w-16" />
          <div className="skel h-3 w-28" />
        </div>
      ))}
    </div>
  );
}

export function SkelTable({ rows = 8, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div className="card overflow-hidden" aria-hidden>
      <div className="flex gap-4 border-b border-line px-4 py-3">
        {Array.from({ length: cols }).map((_, i) => <div key={i} className="skel h-3 flex-1" />)}
      </div>
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="flex items-center gap-4 border-b border-line/60 px-4 py-3.5 last:border-0">
          {Array.from({ length: cols }).map((_, c) => (
            <div key={c} className={`skel h-3.5 flex-1 ${c === 0 ? 'max-w-[220px]' : ''}`} style={{ opacity: 1 - r * 0.07 }} />
          ))}
        </div>
      ))}
    </div>
  );
}

export function SkelBlock({ h = 'h-40' }: { h?: string }) {
  return <div className={`card ${h} p-4`} aria-hidden><div className="skel h-full w-full" /></div>;
}

/** The whole-page placeholder for a route change (app/(dash)/loading.tsx). */
export function SkelPage() {
  return (
    <div className="space-y-5" role="status" aria-label="Loading">
      <SkelTitle />
      <SkelCards />
      <SkelTable />
    </div>
  );
}
