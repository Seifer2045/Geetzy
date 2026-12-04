'use client';

import { useActionState, useState } from 'react';
import { deleteTag, saveTag, type TagState } from '@/app/(dash)/tags/actions';
import { TAG_TONES, TONE_LABEL, type TagRow, type TagTone } from '@/lib/tags';
import { TagBadge } from './TagBadge';

/** Make or edit a tag. The badge on the left shows exactly what the app will draw while you type. */
export function TagForm({ tag }: { tag?: TagRow }) {
  const [state, action, pending] = useActionState<TagState, FormData>(saveTag, {});
  const [name, setName] = useState(tag?.name ?? '');
  const [emoji, setEmoji] = useState(tag?.emoji ?? '');
  const [tone, setTone] = useState<TagTone>(tag?.tone ?? 'brand');

  // clear the "new tag" form once after each successful create
  const [cleared, setCleared] = useState<TagState | null>(null);
  if (state.ok && !tag && state !== cleared) {
    setCleared(state);
    setName('');
    setEmoji('');
    setTone('brand');
  }

  return (
    <div className="space-y-3">
      <form action={action} className="grid items-end gap-3 md:grid-cols-12">
        {tag && <input type="hidden" name="id" value={tag.id} />}
        <input type="hidden" name="tone" value={tone} />
        <div className="md:col-span-2">
          <span className="label">Preview</span>
          <div className="flex h-10 items-center rounded-xl border border-dashed border-line px-3">
            <TagBadge name={name || 'Tag'} tone={tone} emoji={emoji} />
          </div>
        </div>
        <div className="md:col-span-2">
          <label className="label" htmlFor={`emoji-${tag?.id ?? 'new'}`}>Emoji</label>
          <input id={`emoji-${tag?.id ?? 'new'}`} name="emoji" value={emoji} onChange={(e) => setEmoji(e.target.value)}
            className="input" maxLength={8} placeholder="🔥" />
        </div>
        <div className="md:col-span-3">
          <label className="label" htmlFor={`name-${tag?.id ?? 'new'}`}>Name</label>
          <input id={`name-${tag?.id ?? 'new'}`} name="name" value={name} onChange={(e) => setName(e.target.value)}
            className="input" maxLength={20} placeholder="e.g. Hot pick" required />
        </div>
        <div className="md:col-span-4">
          <span className="label">Colour</span>
          <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Tag colour">
            {TAG_TONES.map((t) => (
              <button
                key={t}
                type="button"
                role="radio"
                aria-checked={tone === t}
                title={TONE_LABEL[t]}
                onClick={() => setTone(t)}
                className={`rounded-lg p-0.5 transition ${tone === t ? 'ring-2 ring-violet' : 'opacity-70 hover:opacity-100'}`}
              >
                <TagBadge name={TONE_LABEL[t]} tone={t} size="sm" />
              </button>
            ))}
          </div>
        </div>
        <label className="flex items-center gap-2 pb-2 text-sm md:col-span-1">
          <input name="is_active" type="checkbox" defaultChecked={tag?.is_active ?? true} /> Show
        </label>
        <div className="flex gap-2 md:col-span-12">
          <button className="btn-primary" disabled={pending}>{tag ? 'Save' : 'Add tag'}</button>
        </div>
      </form>
      {state.error && <p className="text-sm text-danger">{state.error}</p>}
      {state.ok && tag && <p className="text-sm text-ok">Saved ✓</p>}
      {tag && <DeleteTag id={tag.id} uses={tag.uses ?? 0} />}
    </div>
  );
}

function DeleteTag({ id, uses }: { id: string; uses: number }) {
  const [state, action, pending] = useActionState<TagState, FormData>(deleteTag, {});
  return (
    <form
      action={action}
      onSubmit={(e) => {
        const msg = uses
          ? `Delete this tag? ${uses} template(s) on the Home screen will show no badge (they stay on Home).`
          : 'Delete this tag?';
        if (!window.confirm(msg)) e.preventDefault();
      }}
      className="flex items-center gap-2"
    >
      <input type="hidden" name="id" value={id} />
      <button className="btn-danger px-3 py-1 text-xs" disabled={pending}>Delete tag</button>
      {state.error && <span className="text-xs text-danger">{state.error}</span>}
    </form>
  );
}
