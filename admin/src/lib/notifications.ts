/** Admin notifications: shared types and labels (server + client). DB: supabase/migrations/20261218000000_notifications.sql */

export type CampaignKind = 'push' | 'popup';
export type PopupType = 'scratch' | 'update' | 'info';
export type AudienceType = 'all' | 'user' | 'segment';
export type Segment = 'new_7d' | 'never_paid' | 'unpaid_preview';
export type CampaignStatus = 'draft' | 'scheduled' | 'sending' | 'sent' | 'cancelled' | 'failed';

export type Audience = { type: AudienceType; user_id?: string; segment?: Segment; min_version?: string; max_version?: string };
export type RewardCfg = { kind: 'credit' | 'discount'; credits?: number; percent_off?: number; amount_off?: number; valid_days?: number; win_chance?: number };
export type UpdateCfg = { force: boolean; min_version: string; store_url?: string };

export type CampaignRow = {
  id: string;
  kind: CampaignKind;
  popup_type: PopupType | null;
  title: string;
  body: string;
  image_path: string | null;
  cta_label: string | null;
  cta_route: string | null;
  audience: Audience;
  also_push: boolean;
  reward: RewardCfg | null;
  update_cfg: UpdateCfg | null;
  schedule_at: string | null;
  ends_at: string | null;
  status: CampaignStatus;
  targeted: number;
  sent: number;
  failed: number;
  error: string | null;
  sent_at: string | null;
  created_at: string;
};

export type CampaignStats = { campaign_id: string; inbox: number; opened: number; seen: number; closed: number; scratched: number; won: number };

export const SEGMENTS: { value: Segment; label: string; hint: string }[] = [
  { value: 'new_7d', label: 'New this week', hint: 'Joined in the last 7 days' },
  { value: 'never_paid', label: 'Never paid', hint: 'No paid or unlocked video yet' },
  { value: 'unpaid_preview', label: 'Preview waiting', hint: 'Has a finished preview they have not unlocked' },
];

/** Screens a notification can open in the app (expo-router paths). Templates/categories are added from the DB. */
export const BASE_ROUTES: { value: string; label: string }[] = [
  { value: '/', label: 'Home' },
  { value: '/create/templates', label: 'All templates' },
  { value: '/explore', label: 'Explore' },
  { value: '/library', label: 'Library (their videos)' },
  { value: '/notifications', label: 'Notifications' },
];

export const kindLabel = (c: Pick<CampaignRow, 'kind' | 'popup_type'>) =>
  c.kind === 'push' ? 'Push' : c.popup_type === 'scratch' ? 'Scratch card' : c.popup_type === 'update' ? 'Update app' : 'Notice';

export const audienceLabel = (a: Audience, userEmail?: string | null) => {
  const base =
    a.type === 'all' ? 'All users' : a.type === 'user' ? userEmail || 'One user' : SEGMENTS.find((s) => s.value === a.segment)?.label ?? 'Segment';
  const v = a.min_version || a.max_version ? ` · app ${a.min_version ?? 'any'}–${a.max_version ?? 'any'}` : '';
  return base + v;
};

export const prizeLabel = (r: RewardCfg | null) => {
  if (!r) return '';
  const chance = r.win_chance != null && r.win_chance < 100 ? ` · ${r.win_chance}% win` : '';
  if (r.kind === 'credit') return `${r.credits ?? 1} free HD video${(r.credits ?? 1) > 1 ? 's' : ''}${chance}`;
  return `${r.percent_off ? `${r.percent_off}% off` : `₹${r.amount_off} off`}, ${r.valid_days ?? 7} days${chance}`;
};

/** "1.3.2" style versions only (what the app reports). */
export const VERSION_RE = /^\d{1,3}(\.\d{1,2}){0,2}$/;

/** A datetime-local value typed in India time → ISO (the admin works in IST). */
export const istToIso = (local: string) => new Date(`${local}:00+05:30`).toISOString();
