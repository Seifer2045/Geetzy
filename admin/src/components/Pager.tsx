import Link from 'next/link';
import { PAGE_SIZE, PAGE_SIZES } from '@/lib/pagination';

/**
 * Newest · ← Newer · Older → for a keyset-paged list, plus "per page" links.
 * `params` = the list's own filters (kept on every link).
 */
export function Pager({
  path, params = {}, newer, older, first, size, shown, total, noun = 'rows', paramPrefix = '',
}: {
  path: string; params?: Record<string, string | undefined>; newer: string | null; older: string | null; first: boolean;
  size: number; shown: number; total?: number | null; noun?: string;
  /** For a page with several lists (the user page tabs): cursor params get this prefix. */
  paramPrefix?: string;
}) {
  const href = (extra: Record<string, string | undefined>) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries({ ...params, ...extra })) if (v) q.set(k, v);
    const s = q.toString();
    return s ? `${path}?${s}` : path;
  };
  const sizeKey = `${paramPrefix}size`;
  const sizeParam = size === PAGE_SIZE ? undefined : String(size);
  const btn = 'btn-glass px-3 py-1.5 text-xs';
  const off = `${btn} pointer-events-none opacity-40`;

  return (
    <nav className="flex flex-wrap items-center gap-2 text-xs text-ink-muted" aria-label="Pages">
      <span className="mr-1 tabular-nums">
        {shown === 0 ? `No ${noun}` : `${shown} ${noun} on this page`}
        {total != null && <> · {total.toLocaleString('en-IN')} in all</>}
      </span>
      <Link className={first ? off : btn} aria-disabled={first} href={href({ [sizeKey]: sizeParam })}>« Newest</Link>
      <Link className={newer ? btn : off} aria-disabled={!newer}
        href={newer ? href({ [`${paramPrefix}cursor`]: newer, [`${paramPrefix}dir`]: 'newer', [sizeKey]: sizeParam }) : '#'}>← Newer</Link>
      <Link className={older ? btn : off} aria-disabled={!older}
        href={older ? href({ [`${paramPrefix}cursor`]: older, [sizeKey]: sizeParam }) : '#'}>Older →</Link>
      <span className="ml-auto flex items-center gap-1">
        Per page
        {PAGE_SIZES.map((n) => (
          <Link key={n} href={href({ [sizeKey]: n === PAGE_SIZE ? undefined : String(n) })}
            className={`rounded-lg px-2 py-1 tabular-nums ${n === size ? 'bg-white/10 text-ink' : 'hover:bg-white/5'}`}>{n}</Link>
        ))}
      </span>
    </nav>
  );
}
