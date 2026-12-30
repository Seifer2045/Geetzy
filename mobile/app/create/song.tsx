import { useEffect, useRef, useState } from 'react';
import { StyleSheet, TextInput, View } from 'react-native';
import type { KeyboardAwareScrollViewRef } from 'react-native-keyboard-controller';
import { router } from 'expo-router';
import * as DocumentPicker from 'expo-document-picker';
import * as Haptics from 'expo-haptics';
import Animated, {
  FadeIn,
  FadeOut,
  LayoutAnimationConfig,
  LinearTransition,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withSequence,
  withTiming,
  type SharedValue,
} from 'react-native-reanimated';
import Svg, { Path, Rect } from 'react-native-svg';
import { useBilling, useMakeSongDraft, useTemplate } from '@/api/hooks';
import { ApiError } from '@/api/http';
import type { Trait } from '@/api/types';
import { recentDeviceAudio as sampleDeviceAudio } from '@/api/mockData';
import {
  AppText,
  Button,
  CostLine,
  Chip,
  GlassCard,
  GradientFill,
  Icon,
  PressableScale,
  Screen,
  Segmented,
  SongPlayer,
  StepRail,
  StepSlide,
  StickyFooter,
  TopBar,
  showAlert,
  type IconName,
  BrandLoader,
} from '@/components';
import { openPaywall } from '@/billing/paywall';
import { env } from '@/config/env';
import { LANGUAGES, MAX_IDEA, MAX_TRAITS, MOODS, MUSIC_STYLES, RELATIONSHIPS, SINGERS, TRAITS } from '@/constants/catalog';
import { useStartGift } from '@/hooks/useStartGift';
import { useFontFamily } from '@/i18n/font';
import { useT, type Messages } from '@/i18n';
import { giftWords, useCreateFlow } from '@/store/createFlow';
import { colors, enterUp, exitUp, FONT_CAP_TEXT, FONT_CAP_TIGHT, fonts, gradients, layout, radius, screenPadding, spacing, stagger, useLayout } from '@/theme';
import { formatTime } from '@/utils/format';
import { songTitle } from '@/utils/lyrics';

const MAX_MB = 20;

// ---------------------------------------------------------------- shared bits
const Cover = ({ size, colors: c }: { size: number; colors: readonly [string, string, ...string[]] }) => (
  <GradientFill colors={c} vertical style={{ width: size, height: size, borderRadius: size * 0.25, alignItems: 'center', justifyContent: 'center' }}>
    <Icon name="music" size={size * 0.42} strokeWidth={2} />
  </GradientFill>
);

const Checkbox = ({ checked }: { checked: boolean }) => (
  <Svg width={20} height={20} viewBox="0 0 24 24">
    {checked ? (
      <>
        <Rect x="2" y="2" width="20" height="20" rx="6" fill={colors.pink} />
        <Path d="M7 12.5l3 3 7-7" stroke="#FFFFFF" strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" fill="none" />
      </>
    ) : (
      <Rect x="3" y="3" width="18" height="18" rx="5.5" stroke="#5A4A80" strokeWidth={2} fill="none" />
    )}
  </Svg>
);

const Radio = ({ on }: { on: boolean }) => (
  <Svg width={22} height={22} viewBox="0 0 24 24">
    {on ? (
      <>
        <Rect x="2" y="2" width="20" height="20" rx="10" fill={colors.pink} />
        <Path d="M7.5 12.5l3 3 6-6.5" stroke="#FFFFFF" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" fill="none" />
      </>
    ) : (
      <Rect x="2.5" y="2.5" width="19" height="19" rx="9.5" stroke="#5A4A80" strokeWidth={2} fill="none" />
    )}
  </Svg>
);

// ---------------------------------------------------------------- AI song panel
// ONE personal song per video, set up in four short steps shown ONE AT A TIME: the footer button says "Next"
// and slides the next step in from the right; on the last step it says "Make my song". Every step has defaults.
// The user listens, and the SAME song goes into the video.
// `key` = the step's rail label in t.song.steps (looked up at render, so it follows the app language).
const STEPS: { key: 'about' | 'sound' | 'feel' | 'idea'; icon: IconName }[] = [
  { key: 'about', icon: 'user' },
  { key: 'sound', icon: 'music' },
  { key: 'feel', icon: 'smile' },
  { key: 'idea', icon: 'sparkle' },
];
const STEP_COUNT = STEPS.length;
const clip = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const labelOf = <T extends string>(list: { id: T; label: string }[], id: T | null) => list.find((x) => x.id === id)?.label;

// Every choice is needed except the idea (step 4). Language, mood and singer always have a value;
// "Who is X to you?" (not for "For me"), at least one trait and a music style must be picked.
type Missing = 'relationship' | 'traits' | 'musicStyle' | null;
type Choices = { forWhom: string | null; relationship: unknown; traits: unknown[]; musicStyle: unknown };
const missingIn = (i: number, f: Choices): Missing => {
  if (i === 0) {
    if (f.forWhom !== 'me' && !f.relationship) return 'relationship';
    if (f.traits.length === 0) return 'traits';
  }
  if (i === 1 && !f.musicStyle) return 'musicStyle';
  return null;
};
/** First step with a missing choice (-1 = everything needed is filled). */
const firstMissingStep = (f: Choices) => [0, 1, 2].find((i) => missingIn(i, f) !== null) ?? -1;
const missingText = (t: Messages['song'], m: Missing, short: string, forSelf: boolean) =>
  m === 'relationship'
    ? t.missingRelationship(short)
    : m === 'traits'
      ? forSelf
        ? t.missingTraitsSelf
        : t.missingTraits(short)
      : t.missingMusicStyle;

/** Small shake that points at a missing choice after "Next" was tapped too early. */
const Shake = ({ trigger, on, children }: { trigger: number; on: boolean; children: React.ReactNode }) => {
  const x = useSharedValue(0);
  const reduce = useReducedMotion();
  useEffect(() => {
    if (!on || trigger === 0 || reduce) return;
    x.value = withSequence(withTiming(-7, { duration: 55 }), withTiming(7, { duration: 80 }), withTiming(-4, { duration: 70 }), withTiming(0, { duration: 70 }));
  }, [trigger]); // eslint-disable-line react-hooks/exhaustive-deps
  const style = useAnimatedStyle(() => ({ transform: [{ translateX: x.value }] }));
  return <Animated.View style={[styles.group, style]}>{children}</Animated.View>;
};

/**
 * Sentence-case group label. Right side: a green tick once the choice is made (with an optional count),
 * otherwise what to pick ("Pick one"), pink when the user tried to go on without it.
 */
const GroupHead = ({ title, done, need, count, attention = false }: { title: string; done?: boolean; need?: string; count?: string; attention?: boolean }) => (
  <View style={styles.groupHead}>
    <AppText variant="label" style={styles.question} maxScale={FONT_CAP_TIGHT} accessibilityRole="header">
      {title}
    </AppText>
    {count ? (
      <AppText variant="caption" color="faint" maxScale={FONT_CAP_TIGHT}>
        {count}
      </AppText>
    ) : null}
    {done ? (
      <Icon name="check" size={14} strokeWidth={2.8} color={colors.success} />
    ) : need ? (
      <AppText variant="caption" maxScale={FONT_CAP_TIGHT} style={{ color: attention ? colors.pinkSoft : colors.faint, flexShrink: 0 }}>
        {need}
      </AppText>
    ) : null}
  </View>
);

type PanelProps = {
  making: boolean;
  error: string;
  active: number;
  reached: number;
  onSelect: (i: number) => void;
  /** Slide direction shared with the footer buttons (+1 next, -1 back). */
  dir: SharedValue<number>;
  /** Grows each time "Next" is tapped with a choice missing: shakes that group. */
  nudge: number;
  /** The user tried to leave this step with a choice missing: the "Pick …" notes turn pink. */
  attention: boolean;
};

const AiSongPanel = ({ making, error, active, reached, onSelect, dir, nudge, attention }: PanelProps) => {
  const tr = useT();
  const t = tr.song;
  const inputFont = useFontFamily(fonts.medium);
  const flow = useCreateFlow();
  // contentWidth: the screen's centred column (tablets); narrow phone / big font = mood tiles 2 × 2.
  const { contentWidth: width, isNarrow, isLargeText } = useLayout();
  const moodGrid = isNarrow || isLargeText;
  const words = giftWords(flow);
  const name = words.recipientName || t.them;
  const short = clip(name, 14);
  const title = songTitle(words.recipientName || 'Priya', flow.occasion);
  const locked = flow.songDraft !== null;
  const traitsFull = flow.traits.length >= MAX_TRAITS;

  const toggleTrait = (t: Trait) => {
    if (flow.traits.includes(t)) flow.set({ traits: flow.traits.filter((x) => x !== t) });
    else if (!traitsFull) flow.set({ traits: [...flow.traits, t] });
  };

  const missing = missingIn(active, flow);
  const titles = [words.forSelf ? t.aboutYou : t.aboutName(short), t.languageStyle, t.moodSinger, t.yourIdea];
  const helpers = [words.forSelf ? t.helperSelf : t.helperName(short), t.helperSound, t.helperFeel, t.helperIdea];
  const summaries = [
    [!words.forSelf ? labelOf(RELATIONSHIPS, flow.relationship) : undefined, flow.traits.map((x) => labelOf(TRAITS, x)).join(', ')]
      .filter(Boolean)
      .join(', ') || t.notAdded,
    `${labelOf(LANGUAGES, flow.language)}, ${labelOf(MUSIC_STYLES, flow.musicStyle) ?? t.templateStyle}`,
    t.moodSingerSummary(labelOf(MOODS, flow.mood) ?? '', labelOf(SINGERS, flow.singer) ?? ''),
    flow.idea.trim() || t.notAdded,
  ];
  const meta = `${labelOf(LANGUAGES, flow.language)} · ${labelOf(MOODS, flow.mood)} · ${labelOf(SINGERS, flow.singer)} · 0:15`;
  const forLine = words.forSelf ? t.forYou(words.recipientName || '—') : t.forFrom(words.recipientName || '—', words.senderName || '—');

  const stepBody = (i: number) => {
    if (i === 0) {
      return (
        <>
          {!words.forSelf ? (
            <Shake trigger={nudge} on={missing === 'relationship'}>
              <GroupHead title={t.whoIs(short)} done={Boolean(flow.relationship)} need={t.pickOne} attention={attention && missing === 'relationship'} />
              <View style={styles.wrap}>
                {RELATIONSHIPS.map((r) => (
                  <Chip key={r.id} label={r.label} selected={flow.relationship === r.id} onPress={() => flow.set({ relationship: r.id })} />
                ))}
              </View>
            </Shake>
          ) : null}
          <Shake trigger={nudge} on={missing === 'traits'}>
            <GroupHead
              title={words.forSelf ? t.whatLikeSelf : t.whatLike(short)}
              done={flow.traits.length > 0}
              count={flow.traits.length > 0 ? `${flow.traits.length}/${MAX_TRAITS}` : undefined}
              need={t.pickRange(MAX_TRAITS)}
              attention={attention && missing === 'traits'}
            />
            <View style={styles.wrap}>
              {TRAITS.map((x) => (
                <Chip key={x.id} label={x.label} selected={flow.traits.includes(x.id)} onPress={() => toggleTrait(x.id)} />
              ))}
            </View>
          </Shake>
        </>
      );
    }
    if (i === 1) {
      return (
        <>
          <View style={styles.group}>
            <GroupHead title={t.language} done />
            <View style={styles.wrap}>
              {LANGUAGES.map((l) => (
                <Chip key={l.id} label={l.label} selected={flow.language === l.id} onPress={() => flow.set({ language: l.id })} />
              ))}
            </View>
          </View>
          <Shake trigger={nudge} on={missing === 'musicStyle'}>
            <GroupHead title={t.musicStyle} done={Boolean(flow.musicStyle)} need={t.pickOne} attention={attention && missing === 'musicStyle'} />
            <View style={styles.wrap}>
              {MUSIC_STYLES.map((m) => (
                <Chip key={m.id} label={m.label} selected={flow.musicStyle === m.id} onPress={() => flow.set({ musicStyle: m.id })} />
              ))}
            </View>
          </Shake>
        </>
      );
    }
    if (i === 2) {
      return (
        <>
          <View style={styles.group}>
            <GroupHead title={t.mood} done />
            <View style={[styles.moodRow, moodGrid && styles.moodGrid]} accessibilityRole="radiogroup">
              {MOODS.map((m) => {
                const on = flow.mood === m.id;
                return (
                  <PressableScale
                    key={m.id}
                    onPress={() => flow.set({ mood: m.id })}
                    haptic="selection"
                    style={[styles.mood, moodGrid && styles.moodHalf, on && styles.moodOn]}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: on }}
                    accessibilityLabel={t.moodA11y(m.label)}
                  >
                    <Icon name={m.icon} size={20} color={on ? colors.text : colors.textSecondary} />
                    <AppText variant="caption" align="center" numberOfLines={2} maxScale={FONT_CAP_TIGHT} style={{ color: on ? colors.text : colors.textSecondary }}>
                      {m.label}
                    </AppText>
                  </PressableScale>
                );
              })}
            </View>
          </View>
          <View style={styles.group}>
            <GroupHead title={t.singer} done />
            <Segmented size="sm" value={flow.singer} onChange={(v) => flow.set({ singer: v })} options={SINGERS.map((x) => ({ value: x.id, label: x.label }))} />
          </View>
        </>
      );
    }
    return (
      <View style={styles.group}>
        <GroupHead title={t.yourIdea} count={`${flow.idea.length}/${MAX_IDEA}`} />
        <View style={styles.ideaField}>
          <TextInput
            value={flow.idea}
            onChangeText={(v) => flow.set({ idea: v })}
            placeholder={t.ideaPlaceholder}
            placeholderTextColor={colors.faint}
            selectionColor={colors.pink}
            multiline
            maxLength={MAX_IDEA}
            maxFontSizeMultiplier={FONT_CAP_TEXT}
            style={[styles.ideaInput, { fontFamily: inputFont }]}
            accessibilityLabel={t.ideaA11y}
          />
        </View>
        <AppText variant="caption" color="faint">
          {t.noNames}
        </AppText>
      </View>
    );
  };

  return (
    <Animated.View entering={enterUp(0)} exiting={exitUp} style={{ gap: 14 }}>
      {/* Player card: what is happening with the song right now */}
      <View style={styles.playerCard}>
        <GradientFill colors={gradients.player} style={StyleSheet.absoluteFill} />
        <View style={styles.playerShine} />
        <View style={styles.playerHead}>
          <Cover size={48} colors={gradients.brand} />
          <View style={{ flex: 1, gap: 2 }}>
            <AppText variant="label" style={{ fontSize: 15 }} numberOfLines={1}>
              {title}
            </AppText>
            <AppText variant="caption" color="muted" numberOfLines={1}>
              {meta}
            </AppText>
          </View>
        </View>
        {flow.songDraft ? (
          <>
            <SongPlayer uri={flow.songDraft.audioUrl} durationSec={flow.songDraft.durationSec} width={width - screenPadding * 2 - 30} />
            <View style={styles.playerNote}>
              <Icon name="check" size={14} color={colors.success} strokeWidth={2.6} />
              <AppText variant="caption" style={{ flex: 1, color: colors.success }}>
                {t.songReady}
              </AppText>
            </View>
          </>
        ) : making ? (
          <View style={styles.playerNote}>
            <BrandLoader size={36} />
            <AppText variant="caption" color="textSecondary" style={{ flex: 1 }} accessibilityLiveRegion="polite">
              {t.writing(name)}
            </AppText>
          </View>
        ) : (
          <View style={styles.playerNote}>
            <Icon name="music" size={14} color={colors.pinkSoft} />
            <AppText variant="caption" color="textSecondary" style={{ flex: 1 }}>
              {t.threeChoices}
            </AppText>
          </View>
        )}
        {error ? (
          <AppText variant="caption" style={{ color: colors.danger }} accessibilityRole="alert">
            {error}
          </AppText>
        ) : null}
      </View>

      {/* Who it is for + where the user is */}
      <View style={styles.railBlock}>
        <View style={styles.forRow}>
          <AppText variant="caption" color="textSecondary" style={{ flex: 1 }} numberOfLines={1}>
            {forLine}
          </AppText>
          {!locked ? (
            <PressableScale onPress={() => router.back()} hitSlop={10} accessibilityRole="button" accessibilityLabel={t.editA11y}>
              <AppText variant="caption" color="pinkSoft" style={{ fontFamily: fonts.semibold }}>
                {t.edit}
              </AppText>
            </PressableScale>
          ) : null}
        </View>
        <StepRail steps={STEPS.map((s) => t.steps[s.key])} active={locked ? STEP_COUNT - 1 : active} reached={reached} complete={locked} onSelect={making ? undefined : onSelect} />
      </View>

      {/* One step at a time: a new key slides the old card out and the new one in from the side */}
      <LayoutAnimationConfig skipEntering>
        {locked ? (
          <StepSlide key="recap" dir={dir} title={t.recapTitle} helper={t.recapHelper}>
            <View style={styles.recap}>
              {STEPS.map((s, i) => (
                <View key={s.key} style={styles.recapRow}>
                  <View style={styles.recapIcon}>
                    <Icon name={s.icon} size={16} color={colors.pinkSoft} />
                  </View>
                  <View style={{ flex: 1, gap: 2 }}>
                    <AppText variant="caption" color="muted">
                      {titles[i]}
                    </AppText>
                    <AppText variant="body" numberOfLines={2}>
                      {summaries[i]}
                    </AppText>
                  </View>
                </View>
              ))}
            </View>
          </StepSlide>
        ) : (
          <StepSlide key={`step-${active}`} dir={dir} eyebrow={tr.common.stepOf(active + 1, STEP_COUNT)} title={titles[active] ?? ''} helper={helpers[active]} busy={making}>
            {stepBody(active)}
          </StepSlide>
        )}
      </LayoutAnimationConfig>
    </Animated.View>
  );
};

// ---------------------------------------------------------------- Upload panel
// Sample files only exist in mock mode; real users pick a file with Browse.
const recentDeviceAudio = env.useMock ? sampleDeviceAudio : [];

const UploadPanel = () => {
  const t = useT().song;
  const flow = useCreateFlow();

  const browse = async () => {
    const res = await DocumentPicker.getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true, multiple: false });
    if (res.canceled) return;
    const file = res.assets[0];
    if (!file) return;
    if ((file.size ?? 0) > MAX_MB * 1024 * 1024) {
      showAlert(t.fileTooLarge, t.fileTooLargeBody(MAX_MB), undefined, { tone: 'warning' });
      return;
    }
    // 0 = not known yet: the trim screen loads the file and saves its real length.
    flow.set({ upload: { name: file.name, uri: file.uri, durationSec: 0 }, trimStartSec: 0 });
  };

  return (
    <Animated.View entering={enterUp(0)} exiting={exitUp} style={{ gap: 12 }}>
      <View style={styles.dropzone}>
        <GradientFill style={styles.uploadIcon}>
          <Icon name="upload" size={24} strokeWidth={2.2} />
        </GradientFill>
        <AppText variant="label" style={{ fontSize: 15, marginTop: 4 }}>
          {t.chooseFromPhone}
        </AppText>
        <AppText variant="caption" color="muted" style={{ fontFamily: fonts.regular }}>
          {t.formats(MAX_MB)}
        </AppText>
        <Button variant="glass" label={t.browse} onPress={browse} style={{ marginTop: 8 }} />
        <PressableScale onPress={() => showAlert(t.comingSoon, t.voiceSoon)} style={styles.record}>
          <Icon name="mic" size={15} color={colors.pinkSoft} />
          <AppText variant="label" color="pinkSoft" style={{ fontSize: 12 }}>
            {t.recordVoice}
          </AppText>
        </PressableScale>
      </View>

      {flow.upload || recentDeviceAudio.length > 0 ? (
      <>
      <View style={styles.listHead}>
        <AppText variant="title" style={{ fontSize: 15 }}>
          {flow.upload && !recentDeviceAudio.some((a) => a.name === flow.upload?.name) ? t.selected : t.recentOnPhone}
        </AppText>
      </View>
      <GlassCard tone="soft" padding={4} rounded={radius.lg + 2}>
        {flow.upload && !recentDeviceAudio.some((a) => a.name === flow.upload?.name) ? (
          <View style={[styles.fileRow, styles.fileOn]}>
            <Cover size={40} colors={gradients.hero} />
            <View style={{ flex: 1 }}>
              <AppText variant="body" numberOfLines={1}>
                {flow.upload.name}
              </AppText>
              <AppText variant="caption" color="muted">
                {t.fromFiles}
              </AppText>
            </View>
            <Radio on />
          </View>
        ) : null}
        {recentDeviceAudio.map((a) => {
          const on = flow.upload?.name === a.name;
          return (
            <PressableScale
              key={a.id}
              scaleTo={0.99}
              haptic="selection"
              onPress={() => flow.set({ upload: { name: a.name, uri: `mock://${a.id}`, durationSec: a.durationSec }, trimStartSec: 0 })}
              style={[styles.fileRow, on && styles.fileOn]}
              accessibilityRole="radio"
              accessibilityState={{ selected: on }}
            >
              <Cover size={40} colors={a.colors} />
              <View style={{ flex: 1 }}>
                <AppText variant="body" numberOfLines={1}>
                  {a.name}
                </AppText>
                <AppText variant="caption" color="muted" style={{ fontFamily: fonts.regular }}>
                  {`${formatTime(a.durationSec)} · ${a.sizeMb} MB`}
                </AppText>
              </View>
              <Radio on={on} />
            </PressableScale>
          );
        })}
      </GlassCard>
      </>
      ) : null}
    </Animated.View>
  );
};

// ---------------------------------------------------------------- Template song panel ('fixed')
// The template has its own song (made once for everyone). The user can keep it or switch to "My song".
const TemplateSongPanel = ({
  uri,
  title,
  durationSec,
  startSec = 0,
  speaksName = false,
}: {
  uri: string | null | undefined;
  title: string;
  durationSec: number;
  startSec?: number;
  speaksName?: boolean;
}) => {
  const t = useT().song;
  const { contentWidth: width } = useLayout();
  return (
    <Animated.View entering={enterUp(0)} exiting={exitUp} style={{ gap: 14 }}>
      <View style={styles.playerCard}>
        <GradientFill colors={gradients.player} style={StyleSheet.absoluteFill} />
        <View style={styles.playerShine} />
        <View style={styles.playerHead}>
          <Cover size={56} colors={gradients.brand} />
          <View style={{ flex: 1 }}>
            <AppText variant="label" style={{ fontSize: 15 }} numberOfLines={1}>
              {title}
            </AppText>
            <AppText variant="caption" color="muted">
              {t.madeForTemplate(formatTime(durationSec))}
            </AppText>
          </View>
        </View>
        {uri ? <SongPlayer uri={uri} durationSec={durationSec} startSec={startSec} width={width - screenPadding * 2 - 34} /> : null}
        {speaksName ? (
          <View style={styles.generating}>
            <Icon name="mic" size={18} color={colors.pinkSoft} />
            <AppText variant="caption" color="textSecondary" style={{ flex: 1 }}>
              {t.nameSpoken}
            </AppText>
          </View>
        ) : null}
      </View>
      <GlassCard tone="soft" padding={16} style={styles.swapHint}>
        <Icon name="upload" size={16} color={colors.muted} />
        <AppText variant="caption" color="muted" style={{ flex: 1 }}>
          {t.swapHint}
        </AppText>
      </GlassCard>
    </Animated.View>
  );
};

// ---------------------------------------------------------------- Screen
export default function Song() {
  const tr = useT();
  const t = tr.song;
  const flow = useCreateFlow();
  const { start, isPending, uploading, uploadProgress } = useStartGift();

  const { data: tpl } = useTemplate(flow.templateId ?? undefined);
  const makeSong = useMakeSongDraft();
  const billing = useBilling().data;
  const [songError, setSongError] = useState('');
  // Guided steps of the AI panel: one step on screen at a time.
  const [active, setActive] = useState(0);
  /** Highest step the user has reached (those can be opened again from the rail). */
  const [reached, setReached] = useState(0);
  /** +1 = the next step comes in from the right, -1 = going back (in from the left). Read by the slide animations. */
  const dir = useSharedValue(1);
  const scrollRef = useRef<KeyboardAwareScrollViewRef>(null);
  const isLast = active === STEP_COUNT - 1;
  // Required choices: "Next" only moves on when this step is filled; the rail never skips past an unfilled step.
  const forSelf = flow.forWhom === 'me';
  const missing = missingIn(active, flow);
  const firstMissing = firstMissingStep(flow);
  const reachable = firstMissing < 0 ? reached : Math.min(reached, firstMissing);
  const [nudge, setNudge] = useState(0);
  /** Step on which "Next" was tapped too early (its "Pick …" notes and the footer hint turn pink). */
  const [triedOn, setTriedOn] = useState(-1);
  const short = clip(giftWords(flow).recipientName || t.them, 14);

  const go = (i: number) => {
    if (i === active || i < 0 || i >= STEP_COUNT) return;
    dir.value = i > active ? 1 : -1;
    setActive(i);
    setReached((r) => Math.max(r, i));
    setTriedOn(-1);
    // A tall step must not open half-way down the page.
    scrollRef.current?.scrollTo({ y: 0, animated: true });
  };

  /** Points at what is missing: pink notes, a shake on that group and a warning buzz. */
  const flagMissing = () => {
    setTriedOn(active);
    setNudge((n) => n + 1);
    void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning);
  };

  const onNext = () => {
    if (missing) flagMissing();
    else go(active + 1);
  };

  const onMakeSong = () => {
    if (!flow.templateId) {
      showAlert(t.pickTemplateFirst, undefined, undefined, { tone: 'warning' });
      return;
    }
    // A choice was cleared on an earlier step (after going back): slide back to that step first.
    if (firstMissing >= 0) {
      go(firstMissing);
      return;
    }
    // The song belongs to a video that will need credits: ask first, not after the song is made.
    if (billing && !billing.canMakeVideo) {
      openPaywall();
      return;
    }
    setSongError('');
    makeSong.mutate(
      {
        draftId: flow.draftId,
        templateId: flow.templateId,
        ...giftWords(flow),
        mood: flow.mood,
        singer: flow.singer,
        prefs: {
          language: flow.language,
          musicStyle: flow.musicStyle,
          relationship: flow.forWhom === 'me' ? null : flow.relationship,
          traits: flow.traits,
          idea: flow.idea.trim(),
        },
      },
      {
        onSuccess: (draft) => {
          dir.value = 1;
          flow.set({ songDraft: draft });
          scrollRef.current?.scrollTo({ y: 0, animated: true });
        },
        onError: (e) => {
          if (e instanceof ApiError && e.code === 'insufficient_credits') openPaywall();
          else setSongError(e instanceof Error ? e.message : t.songFailed);
        },
      },
    );
  };
  const mode = tpl?.songMode ?? 'ai';
  // ai = personal AI song only · upload = own song only · fixed = the template's song, or the user's own song.
  const isUpload = mode === 'upload' || (mode === 'fixed' && flow.songSource === 'upload');
  const templateSong = mode === 'fixed' && !isUpload;

  return (
    <Screen
      scrollRef={scrollRef}
      glow="violet"
      contentStyle={{ gap: 12 }}
      footer={
        <StickyFooter>
          {!isUpload && (templateSong || flow.songDraft || isLast) ? <CostLine /> : null}
          {isUpload ? (
            <>
              <PressableScale onPress={() => flow.set({ rightsConfirmed: !flow.rightsConfirmed })} style={styles.rights} scaleTo={0.99} accessibilityRole="checkbox" accessibilityState={{ checked: flow.rightsConfirmed }}>
                <Checkbox checked={flow.rightsConfirmed} />
                <AppText variant="caption" color="textSecondary" style={{ flex: 1 }}>
                  {t.rights}
                </AppText>
              </PressableScale>
              <Button label={t.nextTrim} disabled={!flow.upload || !flow.rightsConfirmed} onPress={() => router.push('/create/trim')} />
            </>
          ) : templateSong ? (
            <Button
              label={uploading ? t.uploading(Math.round(uploadProgress * 100)) : t.useSong}
              loading={isPending && !uploading}
              disabled={isPending}
              onPress={start}
            />
          ) : !flow.songDraft ? (
            // One button moves through the steps ("Next"); on the last step it makes the song.
            <>
            {missing ? (
              <Animated.View key={missing} entering={FadeIn.duration(200)} exiting={FadeOut.duration(150)} style={styles.footerHint}>
                <Icon name="info" size={13} color={triedOn === active ? colors.pinkSoft : colors.muted} />
                <AppText variant="caption" style={{ color: triedOn === active ? colors.pinkSoft : colors.muted, flexShrink: 1 }} accessibilityLiveRegion="polite">
                  {t.toContinue(missingText(t, missing, short, forSelf))}
                </AppText>
              </Animated.View>
            ) : null}
            <View style={styles.footerRow}>
              {active > 0 ? (
                <Animated.View entering={FadeIn.duration(200)} exiting={FadeOut.duration(150)}>
                  <PressableScale
                    onPress={() => go(active - 1)}
                    disabled={makeSong.isPending}
                    haptic="selection"
                    style={styles.backBtn}
                    accessibilityRole="button"
                    accessibilityLabel={t.backToStep(active)}
                  >
                    <Icon name="back" size={22} strokeWidth={2.2} />
                  </PressableScale>
                </Animated.View>
              ) : null}
              {/* Dimmed (not disabled) while a choice is missing: a tap explains what to pick instead of doing nothing. */}
              <Animated.View layout={LinearTransition.duration(220)} style={{ flex: 1, opacity: missing ? 0.5 : 1 }}>
                <Button
                  label={isLast ? (makeSong.isPending ? t.makingSong : t.makeSong) : tr.common.next}
                  icon={isLast ? <Icon name="sparkle" size={18} /> : undefined}
                  iconAfter={isLast ? undefined : <Icon name="arrowRight" size={18} strokeWidth={2.4} />}
                  accessibilityLabel={isLast ? t.makeSong : t.nextA11y(active + 2, STEP_COUNT)}
                  accessibilityHint={missing ? missingText(t, missing, short, forSelf) : undefined}
                  loading={makeSong.isPending}
                  disabled={makeSong.isPending}
                  onPress={isLast ? onMakeSong : onNext}
                />
              </Animated.View>
            </View>
            </>
          ) : (
            <Button
              label={uploading ? t.uploading(Math.round(uploadProgress * 100)) : t.useSong}
              loading={isPending && !uploading}
              disabled={isPending}
              onPress={start}
            />
          )}
        </StickyFooter>
      }
    >
      <TopBar title={t.title} step={3} />
      <View style={{ paddingHorizontal: screenPadding, gap: 12 }}>
        {mode === 'fixed' ? (
          <Animated.View entering={enterUp(stagger(0))}>
            <Segmented
              value={isUpload ? 'upload' : 'template'}
              onChange={(v) => flow.set({ songSource: v === 'upload' ? 'upload' : 'ai' })}
              options={[
                { value: 'template', label: t.templateSong, icon: 'music' },
                { value: 'upload', label: t.mySong, icon: 'upload' },
              ]}
            />
          </Animated.View>
        ) : null}
        {isUpload ? (
          <UploadPanel key="upload" />
        ) : templateSong ? (
          <TemplateSongPanel
            key="template"
            uri={tpl?.songUrl}
            title={t.templateSongTitle(tpl?.name ?? t.templateFallback)}
            durationSec={tpl?.durationSec ?? 15}
            startSec={tpl?.songStartSec ?? 0}
            speaksName={tpl?.songSpeaksName ?? false}
          />
        ) : (
          <AiSongPanel
            key="ai"
            making={makeSong.isPending}
            error={songError}
            active={active}
            reached={reachable}
            onSelect={(i) => (i <= reachable ? go(i) : undefined)}
            dir={dir}
            nudge={nudge}
            attention={triedOn === active}
          />
        )}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  playerCard: { borderRadius: radius.xl + 2, padding: 14, gap: 12, overflow: 'hidden', borderWidth: 1, borderColor: 'rgba(255,77,141,0.35)' },
  playerShine: { position: 'absolute', width: 180, height: 180, borderRadius: 90, top: -80, right: -40, backgroundColor: 'rgba(255,77,141,0.18)' },
  playerHead: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  generating: { minHeight: 54, flexDirection: 'row', alignItems: 'center', gap: 12 },
  playerNote: { minHeight: 36, flexDirection: 'row', alignItems: 'center', gap: 8 },
  railBlock: { gap: 12, paddingHorizontal: 2 },
  forRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  group: { gap: 10 },
  groupHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  // The questions ("Who is Chotu to you?") use the display face, bold, so they read as the thing to answer.
  question: { flex: 1, fontFamily: fonts.display, fontSize: 17, lineHeight: 22, color: colors.text, includeFontPadding: false },
  moodRow: { flexDirection: 'row', gap: 8 },
  moodGrid: { flexWrap: 'wrap' },
  // Two per row: (100% - 8 gap) / 2.
  moodHalf: { flex: 0, flexBasis: '48%', flexGrow: 1 },
  mood: {
    flex: 1,
    minHeight: 64,
    paddingVertical: 8,
    paddingHorizontal: 4,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    borderRadius: radius.md + 2,
    backgroundColor: colors.glassSoft,
    borderWidth: 1,
    borderColor: colors.border,
  },
  moodOn: { backgroundColor: 'rgba(255,77,141,0.16)', borderColor: colors.pink, borderWidth: 1.5 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  ideaField: {
    minHeight: 96,
    borderRadius: radius.lg - 2,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  ideaInput: { color: colors.text, fontFamily: fonts.medium, fontSize: 14, minHeight: 72, textAlignVertical: 'top', padding: 0 },
  recap: { gap: 4 },
  recapRow: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 8 },
  recapIcon: { width: 34, height: 34, borderRadius: 17, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,77,141,0.12)' },
  footerRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  footerHint: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, marginBottom: 10, paddingHorizontal: spacing.sm },
  backBtn: {
    width: layout.buttonHeight,
    height: layout.buttonHeight,
    borderRadius: layout.buttonHeight / 2,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.glass,
    borderWidth: 1,
    borderColor: colors.borderStrong,
  },
  dropzone: {
    alignItems: 'center',
    gap: 6,
    padding: 16,
    paddingTop: 18,
    borderRadius: radius.xl + 2,
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: 'rgba(255,122,168,0.55)',
    backgroundColor: 'rgba(255,255,255,0.03)',
  },
  uploadIcon: { width: 48, height: 48, borderRadius: 16, alignItems: 'center', justifyContent: 'center' },
  record: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 6 },
  listHead: { flexDirection: 'row', justifyContent: 'space-between' },
  fileRow: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 10, borderRadius: 14 },
  fileOn: { backgroundColor: 'rgba(255,77,141,0.10)' },
  rights: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  swapHint: { flexDirection: 'row', alignItems: 'center', gap: 10 },
});
