'use client';

import { useRouter } from 'next/navigation';
import { useTransition } from 'react';
import { refreshOverview } from '@/app/(dash)/actions';

/** "Updated 10:42 · Refresh": the Overview is cached for 60 s; this recounts it right away. */
export function RefreshOverview({ updated }: { updated: string }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  return (
    <div className="flex items-center gap-3 text-xs text-ink-2">
      <span>Updated {updated}</span>
      <button
        className="btn-glass px-3 py-1 text-xs"
        disabled={pending}
        onClick={() =>
          start(async () => {
            await refreshOverview();
            router.refresh();
          })
        }
      >
        {pending ? 'Refreshing…' : 'Refresh'}
      </button>
    </div>
  );
}
