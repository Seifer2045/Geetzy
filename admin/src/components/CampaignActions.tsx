'use client';

import Link from 'next/link';
import { useState, useTransition } from 'react';
import { cancelCampaign, endPopup } from '@/app/(dash)/notifications/actions';

/** Row buttons on the Notifications list: cancel a scheduled send, stop a live pop-up, send a copy. */
export function CampaignActions({ id, canCancel, canEnd }: { id: string; canCancel: boolean; canEnd: boolean }) {
  const [pending, start] = useTransition();
  const [error, setError] = useState('');
  const run = (fn: () => Promise<{ error?: string }>, ask: string) => {
    if (!window.confirm(ask)) return;
    setError('');
    start(async () => {
      const res = await fn();
      if (res.error) setError(res.error);
    });
  };
  return (
    <div className="flex flex-col items-end gap-1.5">
      {canCancel && (
        <button className="btn-glass px-3 py-1 text-xs" disabled={pending} onClick={() => run(() => cancelCampaign(id), 'Cancel this scheduled notification?')}>
          Cancel
        </button>
      )}
      {canEnd && (
        <button className="btn-glass px-3 py-1 text-xs" disabled={pending} onClick={() => run(() => endPopup(id), 'Stop showing this pop-up now?')}>
          End now
        </button>
      )}
      <Link href={`/notifications/new?from=${id}`} className="text-xs text-pink-soft hover:underline">Send a copy</Link>
      {error && <p className="max-w-[140px] text-right text-[11px] text-danger">{error}</p>}
    </div>
  );
}
