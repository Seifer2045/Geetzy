// Keyset ("seek") pagination: every page is one indexed read, as fast on page 500 as on page 1 (OFFSET is not).
// Lists are sorted newest first by (created_at desc, id desc). "Older" continues after the last row; "Newer" goes back
// before the first row (read in ascending order, then reversed).

export const PAGE_SIZE = 25;
export const PAGE_SIZES = [25, 50, 100] as const;

export type Cursor = { t: string; id: string };
export type Dir = 'older' | 'newer';
export type Page = { cursor: Cursor | null; dir: Dir; size: number };

const ISO = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:?\d{2}|Z)?$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function encodeCursor(c: Cursor): string {
  return Buffer.from(JSON.stringify(c)).toString('base64url');
}

/** Only a real timestamp + uuid is accepted: the values go inside a PostgREST filter string. */
export function decodeCursor(raw: string | undefined): Cursor | null {
  if (!raw) return null;
  try {
    const c = JSON.parse(Buffer.from(raw, 'base64url').toString());
    return typeof c.t === 'string' && typeof c.id === 'string' && ISO.test(c.t) && UUID.test(c.id) ? { t: c.t, id: c.id } : null;
  } catch {
    return null;
  }
}

export function pageSize(raw: string | undefined): number {
  const n = Number(raw);
  return (PAGE_SIZES as readonly number[]).includes(n) ? n : PAGE_SIZE;
}

/** Reads ?cursor=&dir=&size= */
export function readPage(sp: { cursor?: string; dir?: string; size?: string }): Page {
  const cursor = decodeCursor(sp.cursor);
  return { cursor, dir: cursor && sp.dir === 'newer' ? 'newer' : 'older', size: pageSize(sp.size) };
}

// The Supabase query builder is chainable; only these three methods are used here.
type Chain = {
  or: (filter: string) => unknown;
  order: (column: string, options: { ascending: boolean }) => unknown;
  limit: (count: number) => unknown;
};

/** Adds the page filter, the order and the limit (one extra row tells whether there is another page). */
export function keyset<Q extends Chain>(q: Q, page: Page, col = 'created_at'): Q {
  const newer = page.dir === 'newer';
  let out = q;
  if (page.cursor) {
    const { t, id } = page.cursor;
    out = out.or(newer
      ? `${col}.gt.${t},and(${col}.eq.${t},id.gt.${id})`
      : `${col}.lt.${t},and(${col}.eq.${t},id.lt.${id})`) as Q;
  }
  out = out.order(col, { ascending: newer }) as Q;
  out = out.order('id', { ascending: newer }) as Q;
  return out.limit(page.size + 1) as Q;
}

export type PageResult<R> = { rows: R[]; newer: string | null; older: string | null; first: boolean };

/** Turns the rows of keyset() into the page to show plus the Newer / Older cursors. */
export function pageOf<R extends { id: string }>(data: R[] | null, page: Page, col = 'created_at'): PageResult<R> {
  const all = data ?? [];
  const more = all.length > page.size;
  const rows = all.slice(0, page.size);
  const cur = (r: R | undefined) => {
    const t = r ? (r as unknown as Record<string, unknown>)[col] : null;
    return r && typeof t === 'string' ? encodeCursor({ t, id: r.id }) : null;
  };
  if (page.dir === 'newer') {
    rows.reverse();
    // read upwards: more rows above = there is a newer page; there is always an older one (we came from it)
    return { rows, newer: more ? cur(rows[0]) : null, older: cur(rows[rows.length - 1]), first: !more };
  }
  return { rows, newer: page.cursor ? cur(rows[0]) : null, older: more ? cur(rows[rows.length - 1]) : null, first: !page.cursor };
}

/** Remove characters that have meaning inside a PostgREST filter string. */
export function safeSearch(q: string | undefined): string {
  return (q ?? '').replace(/[%,()*\\"]/g, ' ').trim().slice(0, 60);
}
