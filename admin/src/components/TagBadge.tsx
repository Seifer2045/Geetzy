import { TONE_CLASS, type TagTone } from '@/lib/tags';

/** The tag as the app draws it on a template card: small, bold, uppercase. */
export function TagBadge({
  name, tone, emoji, size = 'md',
}: { name: string; tone: TagTone; emoji?: string; size?: 'sm' | 'md' }) {
  const s = size === 'sm' ? 'px-1.5 py-[2px] text-[8px]' : 'px-2 py-0.5 text-[10px]';
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-[7px] font-extrabold uppercase tracking-wide shadow ${s} ${TONE_CLASS[tone]}`}>
      {emoji ? <span className="normal-case">{emoji}</span> : null}
      {name}
    </span>
  );
}
