'use client';

import { SortableList } from './SortableList';
import { TagBadge } from './TagBadge';
import { TagForm } from './TagForm';
import { reorderTags } from '@/app/(dash)/tags/actions';
import type { TagRow } from '@/lib/tags';

export function TagSortable({ tags }: { tags: TagRow[] }) {
  return (
    <SortableList
      onSave={reorderTags}
      items={tags.map((t) => ({
        id: t.id,
        node: (
          <details>
            <summary className="flex cursor-pointer list-none items-center gap-3">
              <TagBadge name={t.name} tone={t.tone} emoji={t.emoji} />
              <span className="text-sm text-ink-muted">
                {t.uses ? `On ${t.uses} Home template${t.uses === 1 ? '' : 's'}` : 'Not used yet'}
              </span>
              {!t.is_active && <span className="pill text-ink-faint">Hidden</span>}
              <span className="ml-auto text-xs text-ink-muted">Edit ▾</span>
            </summary>
            <div className="pt-3"><TagForm tag={t} /></div>
          </details>
        ),
      }))}
    />
  );
}
