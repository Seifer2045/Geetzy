'use client';

import { useRouter } from 'next/navigation';
import { useActionState, useEffect, useRef, useState, useTransition } from 'react';
import { createCampaign, searchUsers, sendTestToMe, type CampaignState, type UserHit } from '@/app/(dash)/notifications/actions';
import { Choice, Field, Section } from '@/components/formKit';
import { SEGMENTS, type CampaignRow, type PopupType } from '@/lib/notifications';
import { uploadTemplateFile } from '@/lib/upload';

export type ComposerInitial = { campaign: CampaignRow; imageUrl: string | null; userEmail: string | null };
type Route = { value: string; label: string };

const TITLE_MAX = 65;
const BODY_MAX = 180;

/**
 * Write a push or an in-app pop-up, pick who gets it and when, and see it on a phone while typing.
 * Pushes to everyone need a typed "SEND". "Send test to me" pushes it to the admin's own phone first.
 */
export function NotificationComposer({ routes, adminEmail, initial }: { routes: Route[]; adminEmail: string; initial?: ComposerInitial }) {
  const router = useRouter();
  const c = initial?.campaign;
  const [state, action, saving] = useActionState<CampaignState, FormData>(createCampaign, {});
  const formRef = useRef<HTMLFormElement>(null);

  const [kind, setKind] = useState<'push' | 'popup'>(c?.kind ?? 'push');
  const [popupType, setPopupType] = useState<PopupType>(c?.popup_type ?? 'scratch');
  const [title, setTitle] = useState(c?.title ?? '');
  const [body, setBody] = useState(c?.body ?? '');
  const [imagePath, setImagePath] = useState<string | null>(c?.image_path ?? null);
  const [imageUrl, setImageUrl] = useState<string | null>(initial?.imageUrl ?? null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [ctaLabel, setCtaLabel] = useState(c?.cta_label ?? '');
  const [ctaRoute, setCtaRoute] = useState(c?.cta_route ?? '');
  const [audience, setAudience] = useState<'all' | 'user' | 'segment'>(c?.audience.type ?? 'all');
  const [user, setUser] = useState<UserHit | null>(
    c?.audience.type === 'user' && c.audience.user_id ? { id: c.audience.user_id, email: initial?.userEmail ?? null, full_name: null } : null,
  );
  const [segment, setSegment] = useState(c?.audience.segment ?? 'new_7d');
  const [alsoPush, setAlsoPush] = useState(c?.also_push ?? false);
  const [when, setWhen] = useState<'now' | 'later'>('now');
  const [rewardKind, setRewardKind] = useState<'credit' | 'discount'>(c?.reward?.kind ?? 'discount');
  const [discountMode, setDiscountMode] = useState<'percent' | 'amount'>(c?.reward?.amount_off ? 'amount' : 'percent');
  const [force, setForce] = useState(c?.update_cfg?.force ?? false);
  const [confirm, setConfirm] = useState('');
  const [testMsg, setTestMsg] = useState<CampaignState>({});
  const [testing, startTest] = useTransition();
  const [previewOpen, setPreviewOpen] = useState(true);

  useEffect(() => {
    if (state.ok) router.push('/notifications');
  }, [state.ok, router]);

  const popup = kind === 'popup';
  const pushes = kind === 'push' || alsoPush;
  const needsConfirm = pushes && audience === 'all';

  async function onImage(file: File | undefined) {
    if (!file) return;
    setUploadError('');
    setUploading(true);
    const res = await uploadTemplateFile('notif', file);
    setUploading(false);
    if ('error' in res) {
      setUploadError(res.error);
      return;
    }
    setImagePath(res.path);
    setImageUrl(URL.createObjectURL(file));
  }

  function test() {
    if (!formRef.current) return;
    const fd = new FormData(formRef.current);
    setTestMsg({});
    startTest(async () => setTestMsg(await sendTestToMe(fd)));
  }

  const sendLabel = when === 'later' ? 'Schedule' : popup ? (alsoPush ? 'Publish & send push' : 'Publish pop-up') : 'Send push';

  return (
    <form ref={formRef} action={action} className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="space-y-5">
        <Section n={1} title="What to send" hint="A push shows on the phone's lock screen. A pop-up shows inside the app the next time they open it.">
          <Choice
            name="kind"
            value={kind}
            onChange={(v) => setKind(v as 'push' | 'popup')}
            columns="sm:grid-cols-2"
            options={[
              { value: 'push', label: 'Push notification', hint: 'Lock screen + the in-app Notifications list' },
              { value: 'popup', label: 'In-app pop-up', hint: 'Scratch card, update the app, or a notice' },
            ]}
          />
          {popup && (
            <Field label="Kind of pop-up">
              <Choice
                name="popup_type"
                value={popupType}
                onChange={(v) => setPopupType(v as PopupType)}
                options={[
                  { value: 'scratch', label: 'Scratch card', hint: 'A free video or a discount' },
                  { value: 'update', label: 'Update the app', hint: 'Send them to Play Store' },
                  { value: 'info', label: 'Notice', hint: 'News, offer, information' },
                ]}
              />
            </Field>
          )}
        </Section>

        <Section n={2} title="Message" hint="Short and specific. Say what they get or what to do.">
          <Field label={`Title (${title.length}/${TITLE_MAX})`}>
            <input name="title" className="input" maxLength={TITLE_MAX} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Diwali templates are live" required />
          </Field>
          <Field label={`Message (${body.length}/${BODY_MAX})`}>
            <textarea name="body" className="input min-h-[84px]" maxLength={BODY_MAX} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Festive songs with your photos. Make one for the family." />
          </Field>
          <Field
            label="Picture (optional)"
            hint={popup ? 'Top of the pop-up. Best: 4:3 or wider, no small text.' : 'The big picture in the push and the card in the app. Best: 2:1, under 1 MB.'}
          >
            <input type="hidden" name="image_path" value={imagePath ?? ''} />
            <div className="flex flex-wrap items-center gap-3">
              <label className="btn-glass cursor-pointer">
                {imagePath ? 'Replace picture' : 'Upload picture'}
                <input type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => void onImage(e.target.files?.[0])} />
              </label>
              {imagePath && (
                <button type="button" className="btn-glass" onClick={() => { setImagePath(null); setImageUrl(null); }}>
                  Remove
                </button>
              )}
              {uploading && <span className="text-xs text-gold">Uploading…</span>}
              <span className="text-xs text-ink-faint">jpg / png / webp, up to 1 MB</span>
            </div>
            {uploadError && <p className="mt-1 text-xs text-danger">{uploadError}</p>}
          </Field>
          {popupType !== 'update' || !popup ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={popup && popupType === 'scratch' ? 'Button after a win (optional)' : 'Button text (optional)'} hint={kind === 'push' ? 'Pushes open the screen below when tapped.' : undefined}>
                <input name="cta_label" className="input" maxLength={24} value={ctaLabel} onChange={(e) => setCtaLabel(e.target.value)} placeholder={popupType === 'scratch' ? 'Use it now' : 'Explore templates'} />
              </Field>
              <Field label="Opens">
                <select name="cta_route" className="input" value={ctaRoute} onChange={(e) => setCtaRoute(e.target.value)}>
                  <option value="">{kind === 'push' ? 'Notifications (default)' : 'Nothing'}</option>
                  {routes.map((r) => (
                    <option key={r.value} value={r.value}>{r.label}</option>
                  ))}
                </select>
              </Field>
            </div>
          ) : null}
        </Section>

        {popup && popupType === 'scratch' && (
          <Section n={3} title="Scratch card prize" hint="The server decides who wins; a user can scratch a card only once.">
            <Choice
              name="reward_kind"
              value={rewardKind}
              onChange={(v) => setRewardKind(v as 'credit' | 'discount')}
              columns="sm:grid-cols-2"
              options={[
                { value: 'discount', label: 'Discount on next video', hint: 'Price drops to a lower Play tier' },
                { value: 'credit', label: 'Free HD video', hint: 'Added to their free videos' },
              ]}
            />
            {rewardKind === 'credit' ? (
              <Field label="Free HD videos">
                <input name="credits" type="number" min={1} max={10} defaultValue={c?.reward?.credits ?? 1} className="input w-32" />
              </Field>
            ) : (
              <div className="grid gap-4 sm:grid-cols-3">
                <Field label="Discount type">
                  <select name="discount_mode" className="input" value={discountMode} onChange={(e) => setDiscountMode(e.target.value as 'percent' | 'amount')}>
                    <option value="percent">% off</option>
                    <option value="amount">₹ off</option>
                  </select>
                </Field>
                {discountMode === 'percent' ? (
                  <Field label="% off" hint="100% = a free video">
                    <input name="percent_off" type="number" min={1} max={100} defaultValue={c?.reward?.percent_off ?? 20} className="input" />
                  </Field>
                ) : (
                  <Field label="₹ off">
                    <input name="amount_off" type="number" min={1} max={1000} defaultValue={c?.reward?.amount_off ?? 20} className="input" />
                  </Field>
                )}
                <Field label="Valid for (days)">
                  <input name="valid_days" type="number" min={1} max={90} defaultValue={c?.reward?.valid_days ?? 7} className="input" />
                </Field>
              </div>
            )}
            <Field label="Win chance (%)" hint="100 = everyone wins. Lower = some get “Better luck next time”.">
              <input name="win_chance" type="number" min={1} max={100} defaultValue={c?.reward?.win_chance ?? 100} className="input w-32" />
            </Field>
          </Section>
        )}

        {popup && popupType === 'update' && (
          <Section n={3} title="Update settings" hint="Only phones below this version see it. Once they update, it disappears.">
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Users must have version" hint="e.g. 1.3.0 (Play Console → version name)">
                <input name="update_min_version" className="input" defaultValue={c?.update_cfg?.min_version ?? ''} placeholder="1.3.0" required />
              </Field>
              <Field label="Store link (optional)" hint="Empty = Geetzy on Google Play">
                <input name="store_url" className="input" defaultValue={c?.update_cfg?.store_url ?? ''} placeholder="https://play.google.com/…" />
              </Field>
            </div>
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-line bg-white/[0.04] p-3">
              <input type="checkbox" name="force" checked={force} onChange={(e) => setForce(e.target.checked)} className="mt-1" />
              <span>
                <span className="text-sm font-semibold">Force update</span>
                <span className="block text-xs text-ink-muted">No close button: the app cannot be used until it is updated. Use only when old versions break.</span>
              </span>
            </label>
          </Section>
        )}

        <Section n={popup && popupType !== 'info' ? 4 : 3} title="Who gets it">
          <Choice
            name="audience_type"
            value={audience}
            onChange={(v) => setAudience(v as 'all' | 'user' | 'segment')}
            options={[
              { value: 'all', label: 'All users' },
              { value: 'user', label: 'One user' },
              { value: 'segment', label: 'A group' },
            ]}
          />
          {audience === 'user' && <UserPicker value={user} onChange={setUser} />}
          {audience === 'segment' && (
            <Choice name="segment" value={segment} onChange={(v) => setSegment(v as typeof segment)} options={SEGMENTS.map((s) => ({ value: s.value, label: s.label, hint: s.hint }))} />
          )}
          <details className="rounded-xl border border-line bg-white/[0.03] p-3" open={Boolean(c?.audience.min_version || c?.audience.max_version)}>
            <summary className="cursor-pointer text-sm font-semibold text-ink-2">Only some app versions (optional)</summary>
            <div className="mt-3 grid gap-4 sm:grid-cols-2">
              <Field label="From version">
                <input name="min_version" className="input" defaultValue={c?.audience.min_version ?? ''} placeholder="1.0.0" />
              </Field>
              <Field label="Up to version">
                <input name="max_version" className="input" defaultValue={c?.audience.max_version ?? ''} placeholder="1.2.9" />
              </Field>
            </div>
          </details>
        </Section>

        <Section n={popup && popupType !== 'info' ? 5 : 4} title="When">
          <Choice
            name="when"
            value={when}
            onChange={(v) => setWhen(v as 'now' | 'later')}
            columns="sm:grid-cols-2"
            options={[
              { value: 'now', label: popup ? 'Start now' : 'Send now' },
              { value: 'later', label: 'Schedule', hint: 'India time' },
            ]}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            {when === 'later' && (
              <Field label={popup ? 'Starts at' : 'Send at'}>
                <input name="schedule_at" type="datetime-local" className="input" required />
              </Field>
            )}
            {popup && (
              <Field label="Stop showing at (optional)" hint="Empty = until each user closes it">
                <input name="ends_at" type="datetime-local" className="input" />
              </Field>
            )}
          </div>
          {popup && (
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-line bg-white/[0.04] p-3">
              <input type="checkbox" name="also_push" checked={alsoPush} onChange={(e) => setAlsoPush(e.target.checked)} className="mt-1" />
              <span>
                <span className="text-sm font-semibold">Also send as a push</span>
                <span className="block text-xs text-ink-muted">So people who have not opened the app lately see it too.</span>
              </span>
            </label>
          )}
        </Section>

        <div className="card space-y-3 p-5">
          {needsConfirm && (
            <Field label="Type SEND to confirm" hint="This push goes to every user's phone.">
              <input name="confirm" className="input max-w-[200px] uppercase" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="off" />
            </Field>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <button className="btn-primary" disabled={saving || uploading || (needsConfirm && confirm.trim().toUpperCase() !== 'SEND')}>
              {saving ? 'Saving…' : sendLabel}
            </button>
            {pushes && (
              <button type="button" className="btn-glass" onClick={test} disabled={testing || uploading}>
                {testing ? 'Sending test…' : 'Send test to me'}
              </button>
            )}
            {pushes && <span className="text-xs text-ink-faint">Test goes to the phones signed in as {adminEmail}.</span>}
          </div>
          {state.error && <p className="text-sm text-danger">{state.error}</p>}
          {testMsg.error && <p className="text-sm text-danger">{testMsg.error}</p>}
          {testMsg.message && <p className="text-sm text-ok">{testMsg.message}</p>}
        </div>
      </div>

      <aside className="lg:sticky lg:top-6 lg:self-start">
        <button type="button" className="mb-2 text-xs font-semibold uppercase tracking-wider text-ink-muted lg:pointer-events-none" onClick={() => setPreviewOpen((o) => !o)}>
          Preview on a phone
        </button>
        {previewOpen && (
          <PhonePreview
            kind={kind}
            popupType={popupType}
            title={title}
            body={body}
            imageUrl={imageUrl}
            ctaLabel={ctaLabel}
            force={force}
            rewardKind={rewardKind}
          />
        )}
      </aside>
    </form>
  );
}

// ───────────────────────────────────────────── one-user picker
function UserPicker({ value, onChange }: { value: UserHit | null; onChange: (u: UserHit | null) => void }) {
  const [q, setQ] = useState('');
  const [hits, setHits] = useState<UserHit[]>([]);
  const [, start] = useTransition();

  useEffect(() => {
    if (q.trim().length < 2) {
      setHits([]);
      return;
    }
    const t = setTimeout(() => start(async () => setHits(await searchUsers(q))), 250);
    return () => clearTimeout(t);
  }, [q]);

  if (value) {
    return (
      <div className="flex items-center justify-between gap-3 rounded-xl border border-violet bg-violet/10 p-3">
        <input type="hidden" name="user_id" value={value.id} />
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{value.full_name || value.email || value.id}</p>
          {value.full_name && <p className="truncate text-xs text-ink-muted">{value.email}</p>}
        </div>
        <button type="button" className="btn-glass px-3 py-1 text-xs" onClick={() => onChange(null)}>Change</button>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search email, name or phone" aria-label="Search users" />
      {hits.length > 0 && (
        <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line">
          {hits.map((u) => (
            <li key={u.id}>
              <button type="button" className="w-full px-3 py-2 text-left hover:bg-white/[0.06]" onClick={() => onChange(u)}>
                <span className="block truncate text-sm font-semibold">{u.full_name || u.email}</span>
                {u.full_name && <span className="block truncate text-xs text-ink-muted">{u.email}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
      {q.trim().length >= 2 && hits.length === 0 && <p className="text-xs text-ink-faint">No user found.</p>}
    </div>
  );
}

// ───────────────────────────────────────────── phone preview
function PhonePreview(p: {
  kind: 'push' | 'popup';
  popupType: PopupType;
  title: string;
  body: string;
  imageUrl: string | null;
  ctaLabel: string;
  force: boolean;
  rewardKind: 'credit' | 'discount';
}) {
  const title = p.title || 'Your title';
  const body = p.body || 'Your message shows here.';
  return (
    <div className="mx-auto w-[280px] rounded-[34px] border border-lineStrong bg-black p-2 shadow-glow">
      <div className="relative h-[560px] overflow-hidden rounded-[28px] bg-bg">
        {p.kind === 'push' ? (
          <div className="h-full bg-[radial-gradient(120%_70%_at_30%_0%,#3A1C9B_0%,#0A0A0F_60%)] px-3 pt-10">
            <p className="text-center text-5xl font-light tracking-tight text-white/90">9:41</p>
            <p className="mb-5 text-center text-xs text-white/60">Wednesday, 3 December</p>
            <div className="overflow-hidden rounded-2xl bg-[#211C2C]/95 shadow-xl">
              <div className="flex items-center gap-1.5 px-3 pt-2.5 text-[10px] text-white/60">
                <span className="flex h-4 w-4 items-center justify-center rounded-full bg-brand text-[8px] font-bold text-white">♪</span>
                Geetzy · now
              </div>
              <div className="px-3 pb-2.5 pt-1">
                <p className="text-[13px] font-semibold leading-snug text-white">{title}</p>
                <p className="text-[12px] leading-snug text-white/75">{body}</p>
              </div>
              {p.imageUrl && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={p.imageUrl} alt="" className="aspect-[2/1] w-full object-cover" />
              )}
            </div>
            <p className="mt-3 text-center text-[10px] text-white/45">Expanded push. In the app it is also a card under Notifications.</p>
          </div>
        ) : (
          <div className="flex h-full flex-col items-center justify-center bg-[#06050A] px-4">
            <div className="w-full overflow-hidden rounded-[22px] border border-white/10 bg-raised">
              {p.popupType === 'scratch' ? (
                <div className="px-4 pb-4 pt-4 text-center">
                  <p className="text-[11px] font-semibold text-pink-soft">From Geetzy</p>
                  <p className="mt-0.5 text-[16px] font-extrabold leading-tight">{title}</p>
                  <p className="mt-1 text-[11px] text-ink-muted">{p.body || 'Scratch it to see your gift.'}</p>
                  <div className="mx-auto mt-3 flex h-[130px] w-full flex-col items-center justify-center gap-2 rounded-2xl bg-gradient-to-br from-[#D9D2EE] via-[#B9AFD6] to-[#CFC6E8]">
                    <span className="flex h-12 w-12 items-center justify-center rounded-full border border-[#6E6688]/50 text-[#7E7699]">✦</span>
                    <span className="text-[11px] font-semibold text-[#6E6688]">Scratch here</span>
                  </div>
                  <p className="mt-3 text-[10px] text-ink-muted">{p.rewardKind === 'credit' ? 'A free HD video' : 'A discount on the next video'}</p>
                </div>
              ) : p.popupType === 'update' ? (
                <div className="text-center">
                  <div className="flex h-[100px] items-center justify-center bg-[radial-gradient(60%_80%_at_70%_30%,#7C5CFF_0%,transparent_70%),radial-gradient(50%_70%_at_25%_80%,#FF4D8D_0%,transparent_70%),#2E1A6B]">
                    <span className="flex h-14 w-14 items-center justify-center rounded-full border border-white/30 bg-white/10 text-2xl">↑</span>
                  </div>
                  <div className="px-4 pb-4 pt-3">
                    <p className="text-[16px] font-extrabold leading-tight">{title}</p>
                    <p className="mt-1 text-[11px] text-ink-muted">{body}</p>
                    <div className="mt-4 rounded-xl bg-brand py-2.5 text-[12px] font-bold">{p.ctaLabel || 'Update now'}</div>
                  </div>
                </div>
              ) : (
                <div>
                  {p.imageUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={p.imageUrl} alt="" className="h-[120px] w-full object-cover" />
                  ) : (
                    <div className="h-[120px] bg-[linear-gradient(135deg,#3A1C9B,#8E2DE2,#FF4D8D)]" />
                  )}
                  <div className="px-4 pb-4 pt-3">
                    <p className="text-[16px] font-extrabold leading-tight">{title}</p>
                    <p className="mt-1 text-[11px] text-ink-muted">{body}</p>
                    {p.ctaLabel && <div className="mt-4 rounded-xl bg-brand py-2.5 text-center text-[12px] font-bold">{p.ctaLabel}</div>}
                  </div>
                </div>
              )}
            </div>
            {!(p.popupType === 'update' && p.force) ? (
              <span className="mt-4 flex h-10 w-10 items-center justify-center rounded-full border border-white/20 bg-white/10 text-lg">×</span>
            ) : (
              <p className="mt-4 text-[10px] text-ink-faint">Force update: no close button</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
