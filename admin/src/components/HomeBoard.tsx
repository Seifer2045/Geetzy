'use client';

import Link from 'next/link';
import { useMemo, useState, useTransition } from 'react';
import { addToHome, removeFromHome, reorderHome, setHomeTag } from '@/app/(dash)/home-screen/actions';
import type { TagRow } from '@/lib/tags';
import { SortableList } from './SortableList';
import { TagBadge } from './TagBadge';

export type PickTemplate = {
  id: string; name: string; thumb: string | null; colors: [string, string]; price: number;
  live: boolean; isPhoto: boolean; categoryId: string | null; category: string;
};
export type HomeItem = { id: string; tagId: string | null; template: PickTemplate };

/** Admin "Home screen": the ordered list (drag + one tag each), templates to add, and a live phone preview. */
export function HomeBoard({
  home, tags, templates, categories,
}: { home: HomeItem[]; tags: TagRow[]; templates: PickTemplate[]; categories: { id: string; label: string }[] }) {
  const [msg, setMsg] = useState<{ text: string; bad?: boolean } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [, start] = useTransition();

  // the order shown in the preview follows the list while you drag (reset when the server sends a new list)
  const key = home.map((h) => h.id).join(',');
  const [order, setOrder] = useState(() => home.map((h) => h.id));
  const [lastKey, setLastKey] = useState(key);
  if (key !== lastKey) {
    setLastKey(key);
    setOrder(home.map((h) => h.id));
  }
  const byId = useMemo(() => new Map(home.map((h) => [h.id, h])), [home]);
  const ordered = order.map((id) => byId.get(id)).filter((h): h is HomeItem => !!h);
  const tagById = useMemo(() => new Map(tags.map((t) => [t.id, t])), [tags]);

  function run(id: string, job: () => Promise<{ error?: string }>, done: string) {
    setBusy(id);
    start(async () => {
      const res = await job();
      setBusy(null);
      setMsg(res.error ? { text: res.error, bad: true } : { text: done });
    });
  }

  const onHome = new Set(home.map((h) => h.template.id));
  const hiddenOnHome = ordered.filter((h) => !h.template.live).length;

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
      <div className="space-y-5">
        {/* ── the list */}
        <section className="card p-4">
          <div className="mb-1 flex flex-wrap items-center gap-2">
            <h2 className="text-base font-bold">On the Home screen</h2>
            <span className="pill text-ink-2">{ordered.length} template{ordered.length === 1 ? '' : 's'}</span>
            {hiddenOnHome > 0 && <span className="pill text-gold">{hiddenOnHome} not shown (draft / hidden)</span>}
            <Link href="/tags" className="btn-glass ml-auto px-3 py-1 text-xs">Manage tags</Link>
          </div>
          {msg && <p className={`mb-1 text-xs ${msg.bad ? 'text-danger' : 'text-ok'}`} aria-live="polite">{msg.text}</p>}
          {ordered.length === 0 ? (
            <div className="mt-3 rounded-2xl border border-dashed border-line p-8 text-center">
              <p className="font-semibold">Nothing on the Home screen yet</p>
              <p className="mt-1 text-sm text-ink-muted">
                Add templates from the list below. Until then the app shows the templates marked “Trending”.
              </p>
            </div>
          ) : (
            <SortableList
              onSave={reorderHome}
              onOrderChange={setOrder}
              items={home.map((h, i) => ({
                id: h.id,
                node: (
                  <HomeRow
                    item={h}
                    position={order.indexOf(h.id) + 1 || i + 1}
                    tags={tags}
                    busy={busy === h.id}
                    onTag={(tagId) => run(h.id, () => setHomeTag(h.id, tagId), tagId ? 'Tag saved ✓' : 'Tag removed ✓')}
                    onRemove={() => run(h.id, () => removeFromHome(h.id), `Removed “${h.template.name}” from Home ✓`)}
                  />
                ),
              }))}
            />
          )}
        </section>

        {/* ── templates to add */}
        <AddTemplates
          templates={templates.filter((t) => !onHome.has(t.id))}
          categories={categories}
          busy={busy}
          onAdd={(t) => run(t.id, () => addToHome(t.id), `Added “${t.name}” to Home ✓`)}
        />
      </div>

      {/* ── live preview */}
      <aside className="lg:sticky lg:top-6 lg:self-start">
        <PhonePreview items={ordered.filter((h) => h.template.live)} tagById={tagById} />
      </aside>
    </div>
  );
}

function Thumb({ t, className }: { t: PickTemplate; className: string }) {
  return t.thumb ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={t.thumb} alt="" loading="lazy" className={`object-cover ${className}`} />
  ) : (
    <div className={className} style={{ background: `linear-gradient(160deg, ${t.colors[0]}, ${t.colors[1]})` }} />
  );
}

function HomeRow({
  item, position, tags, busy, onTag, onRemove,
}: {
  item: HomeItem; position: number; tags: TagRow[]; busy: boolean;
  onTag: (tagId: string | null) => void; onRemove: () => void;
}) {
  const t = item.template;
  const current = tags.find((g) => g.id === item.tagId);
  return (
    <div className={`flex flex-wrap items-center gap-3 sm:flex-nowrap ${busy ? 'opacity-60' : ''}`}>
      <span className="w-6 text-center text-xs font-bold text-ink-faint">{position}</span>
      <div className="relative shrink-0">
        <Thumb t={t} className="h-16 w-9 rounded-lg" />
      </div>
      <div className="min-w-0 flex-1">
        <Link href={`/templates/${t.id}`} className="block truncate font-semibold hover:underline">{t.name}</Link>
        <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-ink-muted">
          {t.category && <span>{t.category}</span>}
          <span>· {t.price === 0 ? 'Free' : `₹${t.price}`}</span>
          {t.isPhoto && <span className="pill py-0 text-[10px]">Photo</span>}
          {!t.live && <span className="pill py-0 text-[10px] text-gold">Not in app (draft / hidden)</span>}
        </div>
      </div>
      <div className="flex items-center gap-2">
        {current && <TagBadge name={current.name} tone={current.tone} emoji={current.emoji} size="sm" />}
        <select
          aria-label={`Tag for ${t.name}`}
          value={item.tagId ?? ''}
          disabled={busy}
          onChange={(e) => onTag(e.target.value || null)}
          className="input w-36 py-1.5 text-xs"
        >
          <option value="">No tag</option>
          {tags.map((g) => (
            <option key={g.id} value={g.id}>{g.emoji ? `${g.emoji} ` : ''}{g.name}{g.is_active ? '' : ' (hidden)'}</option>
          ))}
        </select>
        <button type="button" onClick={() => { if (window.confirm(`Remove ${t.name} from the app Home screen?`)) onRemove(); }} disabled={busy} className="btn-glass px-2.5 py-1.5 text-xs" aria-label={`Remove ${t.name} from Home`}>
          Remove
        </button>
      </div>
    </div>
  );
}

function AddTemplates({
  templates, categories, busy, onAdd,
}: {
  templates: PickTemplate[]; categories: { id: string; label: string }[]; busy: string | null;
  onAdd: (t: PickTemplate) => void;
}) {
  const [q, setQ] = useState('');
  const [cat, setCat] = useState<string>('');
  const ql = q.trim().toLowerCase();
  const shown = templates.filter((t) => (!cat || t.categoryId === cat)
    && (!ql || t.name.toLowerCase().includes(ql) || t.id.toLowerCase().includes(ql)));

  return (
    <section className="card p-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h2 className="text-base font-bold">Add templates</h2>
        <span className="text-xs text-ink-muted">Published templates not on Home yet · added at the end</span>
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or ID…" className="input max-w-xs" aria-label="Search templates" />
        <div className="flex flex-wrap gap-1.5">
          {[{ id: '', label: 'All' }, ...categories].map((c) => (
            <button key={c.id || 'all'} type="button" onClick={() => setCat(c.id)}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${cat === c.id ? 'bg-brand text-white' : 'border border-line text-ink-2 hover:bg-white/5'}`}>
              {c.label}
            </button>
          ))}
        </div>
      </div>
      {shown.length === 0 ? (
        <p className="py-6 text-center text-sm text-ink-muted">
          {templates.length === 0 ? 'Every published template is already on the Home screen.' : 'No template matches.'}
        </p>
      ) : (
        <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          {shown.map((t) => (
            <li key={t.id} className="flex items-center gap-3 rounded-xl border border-line bg-white/[0.03] p-2">
              <Thumb t={t} className="h-12 w-7 shrink-0 rounded-md" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold">{t.name}</p>
                <p className="truncate text-[11px] text-ink-muted">{t.category} · {t.price === 0 ? 'Free' : `₹${t.price}`}</p>
              </div>
              <button type="button" onClick={() => onAdd(t)} disabled={busy === t.id}
                className="btn-glass shrink-0 px-2.5 py-1 text-xs" aria-label={`Add ${t.name} to Home`}>
                {busy === t.id ? '…' : '+ Add'}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function PhonePreview({ items, tagById }: { items: HomeItem[]; tagById: Map<string, TagRow> }) {
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-ink-muted">App preview</p>
      <div className="mx-auto w-[270px] rounded-[34px] border border-lineStrong bg-black p-2 shadow-glow">
        <div className="h-[520px] overflow-y-auto rounded-[28px] bg-bg px-3 pb-4 pt-3 [scrollbar-width:none]">
          <div className="mx-auto mb-3 h-1.5 w-16 rounded-full bg-white/15" />
          <div className="mb-2 flex items-baseline justify-between">
            <p className="text-[13px] font-bold">Top templates</p>
            <p className="text-[10px] font-semibold text-pink-soft">See all</p>
          </div>
          {items.length === 0 ? (
            <p className="mt-10 text-center text-[11px] text-ink-muted">Trending templates show here until you add some.</p>
          ) : (
            <div className="grid grid-cols-2 gap-2">
              {items.map((h) => {
                const tag = h.tagId ? tagById.get(h.tagId) : undefined;
                return (
                  <div key={h.id}>
                    <div className="relative overflow-hidden rounded-xl">
                      <Thumb t={h.template} className="aspect-[9/16] w-full" />
                      {tag?.is_active && (
                        <span className="absolute left-1.5 top-1.5"><TagBadge name={tag.name} tone={tag.tone} emoji={tag.emoji} size="sm" /></span>
                      )}
                    </div>
                    <p className="mt-1 truncate text-[10px] font-semibold">{h.template.name}</p>
                    <p className="text-[9px] text-ink-muted">{h.template.price === 0 ? 'Free' : `₹${h.template.price}`}</p>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
