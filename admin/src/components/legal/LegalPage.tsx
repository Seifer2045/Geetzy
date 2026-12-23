import type { Metadata } from 'next';
import Link from 'next/link';
import { Noto_Sans_Devanagari } from 'next/font/google';
import legal from '@/content/legal.json';
import { LEGAL_DOCS, NAV_DOCS, words, type LegalDocKey, type LegalLang } from './words';

// Public pages /terms, /privacy, /refunds and /delete-account (Play Console's "Delete account URL"): no login (excluded in middleware.ts), Play Console's privacy URL, and what the
// app shows in a WebView (`?embed=1` hides this site's header + footer, the app draws its own top bar).
// The text is GENERATED from mobile/src/content/legal.ts + legal.hi.ts by `node scripts/legal-md.cjs` (run in mobile/).

type Bullet = string | { term: string; text: string };
type Block = string | { bullets: Bullet[] };
type Highlight = { icon: 'sparkle' | 'card' | 'refresh' | 'clock'; title: string; text: string };
type Doc = {
  title: string;
  updated: string;
  intro: string;
  highlights?: Highlight[];
  sections: { id: string; heading: string; blocks: Block[] }[];
};
type Legal = { brand: { name: string; supportEmail: string; owner: string } } & Record<LegalLang, Record<LegalDocKey, Doc>>;

const data = legal as Legal;
const { brand } = data;

const deva = Noto_Sans_Devanagari({ subsets: ['devanagari', 'latin'], weight: ['400', '500', '600', '700', '800'], display: 'swap', variable: '--font-deva' });

export type LegalSearch = Promise<{ lang?: string | string[]; embed?: string | string[] }>;

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

export async function readParams(searchParams: LegalSearch) {
  const p = await searchParams;
  const lang: LegalLang = one(p.lang) === 'hi' ? 'hi' : 'en';
  const embed = one(p.embed) === '1';
  return { lang, embed };
}

export async function legalMetadata(key: LegalDocKey, searchParams: LegalSearch): Promise<Metadata> {
  const { lang } = await readParams(searchParams);
  const doc = data[lang][key];
  return {
    title: `${doc.title} · ${brand.name}`,
    description: doc.intro.slice(0, 160),
    // The admin root layout says noindex; these pages are public on purpose.
    robots: { index: true, follow: true },
    alternates: { canonical: `/${key}`, languages: { en: `/${key}`, hi: `/${key}?lang=hi` } },
  };
}

const num = (i: number) => String(i + 1).padStart(2, '0');

/** The support email inside the text becomes a link (in the app the WebView hands it to the mail app). */
function WithEmail({ text }: { text: string }) {
  const parts = text.split(brand.supportEmail);
  if (parts.length === 1) return <>{text}</>;
  return (
    <>
      {parts.map((part, i) => (
        <span key={i}>
          {part}
          {i < parts.length - 1 ? (
            <a href={`mailto:${brand.supportEmail}`} className="font-medium text-pink-soft underline decoration-pink-soft/40 underline-offset-2 hover:decoration-pink-soft">
              {brand.supportEmail}
            </a>
          ) : null}
        </span>
      ))}
    </>
  );
}

function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 512 512" aria-hidden="true">
      <defs>
        <linearGradient id="lgBg" x1="256" y1="0" x2="256" y2="512" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#1C1233" />
          <stop offset="1" stopColor="#0A0712" />
        </linearGradient>
        <linearGradient id="lgMark" x1="150" y1="128" x2="372" y2="392" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#FF4D8D" />
          <stop offset="0.5" stopColor="#C04CF0" />
          <stop offset="1" stopColor="#7C5CFF" />
        </linearGradient>
      </defs>
      <rect width="512" height="512" rx="116" fill="url(#lgBg)" />
      <path d="M343.69 177.04 A118 118 0 1 0 374 256 L 330 256" fill="none" stroke="url(#lgMark)" strokeWidth="60" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="262" y="210" width="24" height="92" rx="12" fill="#FFFFFF" />
      <rect x="224" y="226" width="24" height="60" rx="12" fill="#FFFFFF" />
      <rect x="186" y="238" width="24" height="36" rx="12" fill="#FFFFFF" />
      <path d="M392 190 C393.68 198.96 397.04 202.32 406 204 C397.04 205.68 393.68 209.04 392 218 C390.32 209.04 386.96 205.68 378 204 C386.96 202.32 390.32 198.96 392 190 Z" fill="#FFC857" />
    </svg>
  );
}

const Svg = ({ d, className = 'h-4 w-4' }: { d: string; className?: string }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
    <path d={d} />
  </svg>
);
const icons = {
  clock: 'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z',
  globe: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3Z',
  file: 'M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5ZM14 3v5h5M9 13h6M9 17h4',
  chevronDown: 'm6 9 6 6 6-6',
  help: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01',
  mail: 'M4 6h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1Zm17 1-9 6-9-6',
  arrowUp: 'M12 19V5m-6 6 6-6 6 6',
  sparkle: 'M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3ZM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z',
  card: 'M3 7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7ZM3 10h18M7 15h4',
  refresh: 'M20 11a8 8 0 0 0-14.9-3.5M4 4v4h4M4 13a8 8 0 0 0 14.9 3.5M20 20v-4h-4',
};

/** "At a glance" cards under the intro (only documents with `highlights`, e.g. the refund policy). */
function Highlights({ items, title, hi }: { items: Highlight[]; title: string; hi: boolean }) {
  return (
    <section aria-label={title} className="mt-8">
      <p className={`mb-3 text-xs font-semibold text-ink-muted ${hi ? '' : 'uppercase tracking-wider'}`}>{title}</p>
      <ul className="grid gap-3 sm:grid-cols-2">
        {items.map((h) => (
          <li key={h.title} className="card relative flex gap-3.5 overflow-hidden p-4">
            <span aria-hidden="true" className="pointer-events-none absolute -right-10 -top-10 h-24 w-24 rounded-full bg-magenta/15 blur-2xl" />
            <span className="relative grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand text-white shadow-glow">
              <Svg d={icons[h.icon]} className="h-[18px] w-[18px]" />
            </span>
            <span className="relative min-w-0">
              <span className={`block font-semibold text-ink ${hi ? 'leading-[1.5]' : 'leading-snug'}`}>{h.title}</span>
              <span className={`mt-1 block text-sm text-ink-2 ${hi ? 'leading-[1.75]' : 'leading-relaxed'}`}>{h.text}</span>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function BlockView({ block }: { block: Block }) {
  if (typeof block === 'string') {
    return (
      <p>
        <WithEmail text={block} />
      </p>
    );
  }
  return (
    <ul className="space-y-2.5">
      {block.bullets.map((b, i) => (
        <li key={i} className="flex gap-3">
          <span className="mt-[0.6em] h-1.5 w-1.5 shrink-0 rounded-full bg-brand" aria-hidden="true" />
          <span>
            {typeof b === 'string' ? (
              <WithEmail text={b} />
            ) : (
              <>
                <strong className="font-semibold text-ink">{b.term}: </strong>
                <WithEmail text={b.text} />
              </>
            )}
          </span>
        </li>
      ))}
    </ul>
  );
}

export async function LegalPage({ docKey, searchParams }: { docKey: LegalDocKey; searchParams: LegalSearch }) {
  const { lang, embed } = await readParams(searchParams);
  const w = words[lang];
  const doc = data[lang][docKey];
  const otherKeys = LEGAL_DOCS.filter((k) => k !== docKey);
  const href = (key: LegalDocKey, l: LegalLang = lang) => {
    const q = new URLSearchParams();
    if (l === 'hi') q.set('lang', 'hi');
    if (embed) q.set('embed', '1');
    const s = q.toString();
    return s ? `/${key}?${s}` : `/${key}`;
  };
  const mailto = `mailto:${brand.supportEmail}?subject=${encodeURIComponent(w.mailSubject(brand.name))}`;
  const hi = lang === 'hi';

  const contents = (
    <ol className="space-y-0.5">
      {doc.sections.map((s, i) => (
        <li key={s.id}>
          <a
            href={`#${s.id}`}
            className="flex items-baseline gap-3 rounded-lg px-2.5 py-2 text-sm text-ink-2 transition hover:bg-white/[0.06] hover:text-ink"
          >
            <span className="w-5 shrink-0 text-xs font-semibold tabular-nums text-pink-soft">{num(i)}</span>
            <span>{s.heading}</span>
          </a>
        </li>
      ))}
    </ol>
  );

  return (
    <div
      lang={lang}
      id="top"
      className={`legal-page relative min-h-screen overflow-x-clip ${deva.variable}`}
      style={hi ? { fontFamily: 'var(--font-deva), var(--font-inter), system-ui, sans-serif' } : undefined}
    >
      {/* Soft brand glow behind the hero (decoration only). */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 h-[520px] overflow-hidden">
        <div className="absolute -top-40 left-1/2 h-[420px] w-[720px] -translate-x-1/2 rounded-full bg-violet/25 blur-[120px]" />
        <div className="absolute -top-24 left-[12%] h-[260px] w-[360px] rounded-full bg-pink/15 blur-[110px]" />
      </div>

      {embed ? null : (
        <header className="sticky top-0 z-20 border-b border-line bg-bg/85 backdrop-blur-md">
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
            <Link href={href(docKey)} className="flex items-center gap-2.5" aria-label={brand.name}>
              <LogoMark size={32} />
              <span className="font-sans text-xl font-extrabold tracking-tight text-ink">{brand.name.toLowerCase()}</span>
            </Link>
            <nav className="flex items-center gap-0.5 text-[13px] sm:gap-1 sm:text-sm">
              {NAV_DOCS.map((k) => (
                <Link
                  key={k}
                  href={href(k)}
                  aria-current={k === docKey ? 'page' : undefined}
                  className={`rounded-full px-2.5 py-1.5 font-medium transition sm:px-3.5 ${
                    k === docKey ? 'bg-white/[0.08] text-ink' : 'text-ink-muted hover:text-ink'
                  }`}
                >
                  {w.nav[k]}
                </Link>
              ))}
            </nav>
          </div>
        </header>
      )}

      <main className={`relative mx-auto px-5 sm:px-8 ${embed ? 'max-w-3xl pb-10 pt-4' : 'max-w-6xl pb-20 pt-12 sm:pt-16'}`}>
        {/* Hero */}
        <div className={embed ? 'max-w-3xl' : 'max-w-3xl lg:ml-[300px]'}>
          <p className={`text-xs font-semibold text-pink-soft ${hi ? '' : 'uppercase tracking-[0.18em]'}`}>{w.overline}</p>
          <h1 className={`mt-3 font-extrabold text-ink ${embed ? 'text-3xl' : 'text-4xl sm:text-5xl'} ${hi ? 'leading-[1.35]' : 'leading-[1.1] tracking-tight'}`}>
            {doc.title}
          </h1>
          <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
            <span className="inline-flex items-center gap-1.5 text-ink-muted">
              <Svg d={icons.clock} />
              {w.lastUpdated(doc.updated)}
            </span>
            <Link
              href={href(docKey, hi ? 'en' : 'hi')}
              lang={hi ? 'en' : 'hi'}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-white/[0.04] px-3 py-1 font-medium text-pink-soft transition hover:border-pink-soft/50 hover:bg-white/[0.08]"
              style={hi ? { fontFamily: 'var(--font-inter), system-ui, sans-serif' } : { fontFamily: 'var(--font-deva), var(--font-inter), sans-serif' }}
            >
              <Svg d={icons.globe} />
              {w.readIn}
            </Link>
          </div>
          {doc.intro.split('\n\n').map((para, i, all) => (
            <p
              key={i}
              className={
                // The Hindi documents start with a short "English prevails" note: shown smaller, as a note.
                all.length > 1 && i === 0
                  ? 'mt-6 border-l-2 border-pink-soft/50 pl-3 text-sm leading-[1.8] text-ink-muted'
                  : `${i === 0 ? 'mt-6' : 'mt-4'} text-[17px] text-ink-2 ${hi ? 'leading-[1.85]' : 'leading-relaxed'}`
              }
            >
              {para}
            </p>
          ))}
          {doc.highlights?.length ? <Highlights items={doc.highlights} title={w.atAGlance} hi={hi} /> : null}
        </div>

        <div className={`mt-10 ${embed ? '' : 'lg:grid lg:grid-cols-[260px_minmax(0,1fr)] lg:gap-10'}`}>
          {/* Contents: sticky sidebar on wide screens. */}
          {embed ? null : (
            <aside className="hidden lg:block">
              <nav aria-label={w.onThisPage} className="sticky top-24 max-h-[calc(100vh-7rem)] overflow-y-auto pr-1">
                <p className="mb-2 px-2.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">{w.onThisPage}</p>
                {contents}
              </nav>
            </aside>
          )}

          <div className="min-w-0 max-w-3xl">
            {/* Contents: collapsible card on phones and in the app. */}
            <details className={`group card mb-10 ${embed ? '' : 'lg:hidden'}`}>
              <summary className="flex cursor-pointer list-none items-center gap-3 p-3.5">
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-white/[0.06] text-ink">
                  <Svg d={icons.file} className="h-[18px] w-[18px]" />
                </span>
                <span className="flex-1">
                  <span className="block font-medium text-ink">{w.onThisPage}</span>
                  <span className="block text-xs text-ink-muted">{w.sections(doc.sections.length)}</span>
                </span>
                <span className="text-ink-muted transition-transform duration-200 group-open:rotate-180">
                  <Svg d={icons.chevronDown} className="h-[18px] w-[18px]" />
                </span>
              </summary>
              <div className="border-t border-line px-1.5 py-2">{contents}</div>
            </details>

            {/* Sections */}
            <div className="space-y-12">
              {doc.sections.map((s, i) => (
                <section key={s.id} id={s.id} className="scroll-mt-24" aria-labelledby={`h-${s.id}`}>
                  <div className="flex items-baseline gap-4">
                    <span className="w-7 shrink-0 bg-brand bg-clip-text text-sm font-bold tabular-nums text-transparent">{num(i)}</span>
                    <h2 id={`h-${s.id}`} className={`text-xl font-bold text-ink sm:text-[22px] ${hi ? 'leading-[1.5]' : 'leading-snug tracking-tight'}`}>
                      {s.heading}
                    </h2>
                  </div>
                  <div className={`mt-4 space-y-4 text-[15px] sm:pl-11 text-ink-2 ${hi ? 'leading-[1.85]' : 'leading-[1.7]'}`}>
                    {s.blocks.map((b, j) => (
                      <BlockView key={j} block={b} />
                    ))}
                  </div>
                </section>
              ))}
            </div>

            {/* Contact */}
            <div className="card relative mt-14 overflow-hidden p-6 sm:p-8">
              <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-magenta/20 blur-3xl" />
              <div className="relative flex items-center gap-3">
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-white/[0.06] text-ink">
                  <Svg d={icons.help} className="h-[18px] w-[18px]" />
                </span>
                <h2 className="text-lg font-bold text-ink">{w.questionTitle}</h2>
              </div>
              <p className={`relative mt-3 text-[15px] text-ink-2 ${hi ? 'leading-[1.85]' : 'leading-relaxed'}`}>{w.questionText}</p>
              <div className="relative mt-5 flex flex-wrap items-center gap-x-4 gap-y-3">
                <a href={mailto} className="btn-primary px-5 py-2.5">
                  <Svg d={icons.mail} />
                  {w.emailUs}
                </a>
                <span className="text-sm text-ink-muted">{brand.supportEmail}</span>
              </div>
            </div>

            {embed ? null : (
              <a href="#top" className="mt-8 inline-flex items-center gap-1.5 text-sm text-ink-muted transition hover:text-ink">
                <Svg d={icons.arrowUp} />
                {w.backToTop}
              </a>
            )}
          </div>
        </div>
      </main>

      {embed ? null : (
        <footer className="relative border-t border-line">
          <div className="mx-auto flex max-w-6xl flex-col gap-4 px-5 py-8 text-sm text-ink-muted sm:flex-row sm:items-center sm:justify-between sm:px-8">
            <div className="flex items-center gap-2.5">
              <LogoMark size={22} />
              <span>{w.rights(new Date().getFullYear(), brand.owner)}</span>
            </div>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
              {otherKeys.map((k) => (
                <Link key={k} href={href(k)} className="transition hover:text-ink">
                  {data[lang][k].title}
                </Link>
              ))}
              <a href={`mailto:${brand.supportEmail}`} className="transition hover:text-ink">
                {brand.supportEmail}
              </a>
            </div>
          </div>
        </footer>
      )}
    </div>
  );
}
