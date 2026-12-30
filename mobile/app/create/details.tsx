import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { router } from 'expo-router';
import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import Animated, { LinearTransition } from 'react-native-reanimated';
import { useMe, useTemplate } from '@/api/hooks';
import { useStartGift } from '@/hooks/useStartGift';
import {
  AppText,
  Badge,
  BirthdayPicker,
  Button,
  CostLine,
  Chip,
  GlassCard,
  GradientFill,
  Icon,
  Input,
  PressableScale,
  Screen,
  Segmented,
  StickyFooter,
  Toggle,
  TopBar,
  WhoForSheet,
  dateCopy,
  showAlert,
  type IconName,
  BrandBars,
  BrandLoader,
} from '@/components';
import { useAppLanguage, useT, type Messages } from '@/i18n';
import { useAuthStore } from '@/store/auth';
import { firstName, giftWords, useCreateFlow, type ForWhom, type PickedPhoto } from '@/store/createFlow';
import { colors, enterUp, exitUp, FONT_CAP_TIGHT, gradients, radius, screenPadding, spacing, stagger, useLayout } from '@/theme';

const CARD_PAD = spacing.md + 2;
const GAP = 8;
const FUN_FACT_MAX = 40;
/**
 * Short ready-made fun facts: a tap adds one to the field ("Loves chai, Foodie"), a second tap removes it.
 * Kept in ENGLISH in every app language on purpose: the text goes into the fun-fact field, is sent to the server
 * and is drawn in the video, whose fonts cannot draw Devanagari.
 */
const FUN_FACT_IDEAS = [
  'Loves chai',
  'Always late',
  'Foodie',
  'Biryani lover',
  'Sleeps a lot',
  'Selfie expert',
  'Bathroom singer',
  'Gym freak',
  'Netflix addict',
  'Shopping lover',
  'Cricket crazy',
  'Bollywood fan',
  'Travel bug',
  'Full drama',
  'Big heart',
];
const factParts = (text: string) =>
  text
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
const hasFact = (text: string, idea: string) => factParts(text).some((p) => p.toLowerCase() === idea.toLowerCase());
/** Adds or removes one idea. Returns null when adding it would go over the limit. */
const toggleFact = (text: string, idea: string): string | null => {
  const parts = factParts(text);
  if (hasFact(text, idea)) return parts.filter((p) => p.toLowerCase() !== idea.toLowerCase()).join(', ');
  const next = [...parts, idea].join(', ');
  return next.length <= FUN_FACT_MAX ? next : null;
};
/** The sheet waits for the screen's slide-in to finish. */
const SHEET_DELAY_MS = 350;
const whoOptions = (t: Messages): { value: ForWhom; label: string; icon: IconName }[] => [
  { value: 'me', label: t.details.forMe, icon: 'smile' },
  { value: 'other', label: t.details.someoneElse, icon: 'heart' },
];
/** "3" or "3–5" */
const range = (min: number, max: number) => (min === max ? `${min}` : `${min}–${max}`);

// ---------------------------------------------------------------- mosaic maths
// 4 columns. Slot 0 = cover (2×2 cells), slots 1–4 = the right 2×2, then rows of 4. Empty = one wide "Add photos" tile.
type Frame = { left: number; top: number; width: number; height: number };
/** The empty "Add photos" tile at normal font size (it grows with the font: icon + title + hint must fit). */
const EMPTY_HEIGHT = 150;

const mosaic = (innerWidth: number, emptyHeight = EMPTY_HEIGHT) => {
  const s = (innerWidth - GAP * 3) / 4;
  const h = s * 1.15;
  const frame = (i: number): Frame => {
    if (i === 0) return { left: 0, top: 0, width: s * 2 + GAP, height: h * 2 + GAP };
    if (i <= 4) {
      const col = 2 + ((i - 1) % 2);
      const row = Math.floor((i - 1) / 2);
      return { left: col * (s + GAP), top: row * (h + GAP), width: s, height: h };
    }
    const j = i - 5;
    return { left: (j % 4) * (s + GAP), top: (h + GAP) * (2 + Math.floor(j / 4)), width: s, height: h };
  };
  const empty: Frame = { left: 0, top: 0, width: innerWidth, height: emptyHeight };
  const height = (count: number, tiles: number) =>
    count === 0 ? emptyHeight : Math.max(...Array.from({ length: tiles }, (_, i) => frame(i).top + frame(i).height));
  return { frame, empty, height };
};

// ---------------------------------------------------------------- tiles
const tileMotion = { entering: enterUp(0), exiting: exitUp, layout: LinearTransition.duration(220) };

const PhotoTile = ({ photo, index, frame, onRemove, onCover }: { photo: PickedPhoto; index: number; frame: Frame; onRemove: () => void; onCover: () => void }) => {
  const t = useT().details;
  const [loaded, setLoaded] = useState(false);
  const cover = index === 0;
  return (
    <Animated.View {...tileMotion} style={[styles.tile, frame]}>
      <PressableScale
        onPress={onCover}
        disabled={cover}
        haptic="selection"
        style={StyleSheet.absoluteFill}
        accessibilityRole="button"
        accessibilityLabel={cover ? t.coverPhoto : t.photoA11y(index + 1)}
      >
        <Image source={{ uri: photo.uri }} style={StyleSheet.absoluteFill} contentFit="cover" transition={250} onLoad={() => setLoaded(true)} onError={() => setLoaded(true)} />
        {!loaded ? (
          <View style={styles.tileLoading}>
            {cover ? <BrandLoader size={44} /> : <BrandBars color={colors.textSecondary} height={16} />}
          </View>
        ) : null}
        {cover ? (
          <>
            <GradientFill colors={gradients.thumbShade} vertical style={styles.coverShade} />
            <View style={styles.coverBadge}>
              <Badge label={t.coverBadge} tone="brand" />
            </View>
          </>
        ) : null}
      </PressableScale>
      <PressableScale onPress={onRemove} haptic="light" style={styles.remove} hitSlop={8} accessibilityRole="button" accessibilityLabel={t.removePhoto(index + 1)}>
        <Icon name="close" size={10} strokeWidth={2.6} />
      </PressableScale>
    </Animated.View>
  );
};

const AddTile = ({ frame, big, importing, count, min, max, onPress }: { frame: Frame; big: boolean; importing: boolean; count: number; min: number; max: number; onPress: () => void }) => {
  const t = useT().details;
  return (
  <Animated.View {...tileMotion} style={[styles.tile, frame]}>
    {importing ? (
      <View style={[StyleSheet.absoluteFill, styles.add, styles.addBusy]} accessible accessibilityLabel={t.gettingPhotos} accessibilityLiveRegion="polite">
        {big ? <BrandLoader size={48} /> : <BrandBars color={colors.textSecondary} height={16} />}
        {big ? (
          <AppText variant="caption" color="textSecondary" align="center">
            {t.gettingPhotosDots}
          </AppText>
        ) : null}
      </View>
    ) : (
      <PressableScale onPress={onPress} haptic="light" style={[StyleSheet.absoluteFill, styles.add]} accessibilityRole="button" accessibilityLabel={t.addPhotosA11y(count, max)}>
        {big ? (
          <>
            <GradientFill style={styles.addIconBig}>
              <Icon name="plus" size={22} strokeWidth={2.4} />
            </GradientFill>
            <AppText variant="title" maxScale={FONT_CAP_TIGHT}>
              {t.addPhotos}
            </AppText>
            <AppText variant="caption" color="muted" align="center" numberOfLines={3} maxScale={FONT_CAP_TIGHT} style={{ paddingHorizontal: spacing.lg }}>
              {t.addPhotosHint(range(min, max))}
            </AppText>
          </>
        ) : (
          <>
            <View style={styles.addIcon}>
              <Icon name="plus" size={15} color={colors.text} strokeWidth={2.4} />
            </View>
            <AppText variant="micro" color="faint" maxScale={1} style={{ letterSpacing: 0 }}>{`${count}/${max}`}</AppText>
          </>
        )}
      </PressableScale>
    )}
  </Animated.View>
  );
};

// ---------------------------------------------------------------- small bits
/** One scrolling row of fun-fact ideas under the input. Ideas that no longer fit are dimmed. */
const FunFactIdeas = ({ value, onChange }: { value: string; onChange: (v: string) => void }) => (
  <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={styles.ideas}>
    {FUN_FACT_IDEAS.map((idea) => {
      const on = hasFact(value, idea);
      const next = toggleFact(value, idea);
      return (
        <View key={idea} style={next === null ? styles.ideaOff : undefined} pointerEvents={next === null ? 'none' : 'auto'}>
          <Chip label={idea} icon={on ? 'check' : 'plus'} selected={on} onPress={() => next !== null && onChange(next)} />
        </View>
      );
    })}
  </ScrollView>
);

const CardHeader = ({ icon, title, right, iconColor = colors.pinkSoft }: { icon: IconName; title: string; right?: string; iconColor?: string }) => (
  <View style={styles.cardHead}>
    <View style={styles.cardIcon}>
      <Icon name={icon} size={14} color={iconColor} />
    </View>
    <AppText variant="label" style={{ flex: 1, fontSize: 15 }}>
      {title}
    </AppText>
    {right ? (
      <AppText variant="caption" color="muted" maxScale={FONT_CAP_TIGHT} style={{ flexShrink: 0 }}>
        {right}
      </AppText>
    ) : null}
  </View>
);

const Progress = ({ count, min, max }: { count: number; min: number; max: number }) => {
  const t = useT().details;
  const status =
    count < min
      ? { icon: 'image' as const, color: colors.textSecondary, text: t.addMore(min - count) }
      : count < max
        ? { icon: 'check' as const, color: colors.success, text: t.looksGreat(max - count) }
        : { icon: 'check' as const, color: colors.success, text: t.allSet };
  return (
    <View style={{ gap: 6 }}>
      <View style={styles.segments}>
        {Array.from({ length: max }, (_, i) =>
          i < count ? (
            <GradientFill key={i} style={styles.segment} />
          ) : (
            <View key={i} style={[styles.segment, i < min ? styles.segmentNeeded : styles.segmentOptional]} />
          ),
        )}
      </View>
      <View style={styles.statusRow}>
        <Icon name={status.icon} size={12} color={status.color} strokeWidth={2.4} />
        <AppText variant="caption" style={{ color: status.color, flex: 1 }}>
          {status.text}
        </AppText>
      </View>
    </View>
  );
};

// ---------------------------------------------------------------- screen
export default function Details() {
  const tr = useT();
  const t = tr.details;
  const hindi = useAppLanguage() === 'hi';
  // Hindi only: names and the fun fact are drawn in the video, so they must be typed in English letters (not enforced).
  const nameHint = hindi ? t.nameHint : undefined;
  const funFactHint = hindi ? t.funFactHint : undefined;
  const flow = useCreateFlow();
  const { contentWidth, textScale } = useLayout();
  const grid = mosaic(contentWidth - screenPadding * 2 - CARD_PAD * 2, Math.round(EMPTY_HEIGHT * textScale));
  const { data: tpl } = useTemplate(flow.templateId ?? undefined);
  const { data: me } = useMe();
  const loginName = useAuthStore((s) => s.user?.name) ?? '';
  const { start, isPending, uploading, uploadProgress } = useStartGift();
  const [importing, setImporting] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [settled, setSettled] = useState(false);

  const noSong = tpl?.songMode === 'none';
  const min = tpl?.photosMin ?? 3;
  const max = tpl?.photosMax ?? 5;
  const count = flow.photos.length;
  const canAdd = count < max;
  const tiles = count + (canAdd ? 1 : 0);
  const forSelf = flow.forWhom === 'me';
  const words = giftWords(flow);
  // Templates whose video shows a date (e.g. "Birthday is calling… 1 December") use the user's own date:
  // a birthday, an anniversary or another special day (the admin decides). Some also show the year.
  const needsDate = !!tpl?.needsBirthday;
  const needsYear = needsDate && !!tpl?.needsYear;
  const kind = tpl?.dateKind ?? 'birthday';
  const copy = dateCopy(kind, forSelf, tr);
  const userName = me?.name || loginName;
  const myDate = me?.myDates?.[kind] ?? null;

  // Ask "who is it for" once the screen has slid in; every new template asks again (the store resets).
  useEffect(() => {
    const timer = setTimeout(() => setSettled(true), SHEET_DELAY_MS);
    return () => clearTimeout(timer);
  }, []);
  const sheetVisible = settled && (flow.forWhom === null || switching);

  // /me may arrive after the choice: fill your name and saved date then, without touching what was typed.
  useEffect(() => {
    if (flow.forWhom !== 'me') return;
    const s = useCreateFlow.getState();
    if (!s.selfName && userName) s.set({ selfName: firstName(userName) });
    if (myDate && s.birthDay == null && s.birthMonth == null) {
      s.set({ birthDay: myDate.day, birthMonth: myDate.month, birthYear: myDate.year, dateAutoFilled: true });
    }
  }, [flow.forWhom, userName, myDate]);

  const choose = (who: ForWhom) => {
    flow.chooseFor(who, { userName, myDate });
    setSwitching(false);
  };
  const closeSheet = () => {
    if (flow.forWhom === null) router.back(); // must choose: Back leaves for the template
    else setSwitching(false);
  };

  // First thing still missing, shown above the button.
  const dateMissing = needsDate && (flow.birthDay == null || flow.birthMonth == null || (needsYear && flow.birthYear == null));
  const missing =
    flow.forWhom === null
      ? t.missingWho
      : count < min
        ? t.addMore(min - count)
        : words.recipientName.length <= 1
          ? forSelf
            ? t.missingSelfName
            : t.missingNickname
          : !forSelf && words.senderName.length <= 1
            ? t.missingSender
            : dateMissing
              ? copy.missing
              : null;
  const ready = missing === null;

  const pick = async () => {
    if (importing) return;
    const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) {
      showAlert(t.photosNeededTitle, t.photosNeededBody, undefined, { tone: 'warning' });
      return;
    }
    // The picker covers the screen; when it closes, Android still copies the photos, so the loader fills that gap.
    setImporting(true);
    try {
      const res = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsMultipleSelection: true,
        selectionLimit: max - useCreateFlow.getState().photos.length,
        quality: 0.8,
      });
      if (res.canceled) return;
      flow.addPhotos(
        res.assets.map((a, i) => ({ uri: a.uri, id: a.assetId ?? `${a.uri}-${Date.now()}-${i}` })),
        max,
      );
    } catch {
      showAlert(t.addPhotosFailed, tr.common.pleaseTryAgain, undefined, { tone: 'error' });
    } finally {
      setImporting(false);
    }
  };

  return (
    <Screen
      glow="top"
      contentStyle={{ gap: 12 }}
      footer={
        <StickyFooter>
          {missing ? (
            <Animated.View key={missing} entering={enterUp(0)} exiting={exitUp} style={styles.missing}>
              <Icon name="info" size={13} color={colors.muted} />
              <AppText variant="caption" color="muted" style={{ flexShrink: 1 }}>
                {missing}
              </AppText>
            </Animated.View>
          ) : null}
          {noSong ? <CostLine /> : null}
          {noSong ? (
            <Button
              label={uploading ? t.uploading(Math.round(uploadProgress * 100)) : t.create}
              loading={isPending && !uploading}
              disabled={!ready || isPending || importing}
              onPress={start}
            />
          ) : (
            <Button label={tr.common.continue} disabled={!ready || importing} onPress={() => router.push('/create/song')} />
          )}
        </StickyFooter>
      }
    >
      <TopBar title={t.title} step={2} />
      <View style={styles.pad}>
        {/* Who it is for: can be switched any time */}
        <Animated.View entering={enterUp(stagger(0))}>
          <Segmented size="sm" options={whoOptions(tr)} value={flow.forWhom ?? 'other'} onChange={(v) => (flow.forWhom === null ? setSwitching(true) : choose(v))} />
        </Animated.View>

        <Animated.View key={`head-${flow.forWhom}`} entering={enterUp(stagger(1))} style={{ gap: 2 }}>
          <AppText variant="h3">{forSelf ? t.yourVideo : t.whosFor}</AppText>
          <AppText variant="bodySm" color="muted">
            {forSelf ? t.subSelf : t.subOther}
          </AppText>
        </Animated.View>

        {/* Photos */}
        <Animated.View entering={enterUp(stagger(2))}>
          <GlassCard padding={CARD_PAD} rounded={radius.xl} style={{ gap: 12 }}>
            <CardHeader icon="image" title={t.photos} right={t.photosCount(count, range(min, max))} />
            <Animated.View layout={LinearTransition.duration(220)} style={{ height: grid.height(count, tiles) }}>
              {flow.photos.map((p, i) => (
                <PhotoTile key={p.id} photo={p} index={i} frame={grid.frame(i)} onRemove={() => flow.removePhoto(p.id)} onCover={() => flow.makeCover(p.id)} />
              ))}
              {canAdd ? (
                <AddTile key="add" frame={count === 0 ? grid.empty : grid.frame(count)} big={count === 0} importing={importing} count={count} min={min} max={max} onPress={pick} />
              ) : null}
            </Animated.View>
            <Progress count={count} min={min} max={max} />
            {count >= 2 ? (
              <AppText variant="caption" color="faint">
                {t.coverTip}
              </AppText>
            ) : null}
          </GlassCard>
        </Animated.View>

        {/* Names + fun fact: the fields follow the choice */}
        <Animated.View entering={enterUp(stagger(3))}>
          <GlassCard padding={CARD_PAD} rounded={radius.xl} style={{ gap: 12 }}>
            <CardHeader icon="user" title={forSelf ? t.aboutYou : t.aboutThem} />
            {forSelf ? (
              <Animated.View key="me" entering={enterUp(0)} style={{ gap: 12 }}>
                <Input
                  size="sm"
                  label={t.yourName}
                  hint={nameHint}
                  value={flow.selfName}
                  onChangeText={(v) => flow.set({ selfName: v })}
                  placeholder={firstName(userName) || t.yourName}
                  autoCapitalize="words"
                  maxLength={20}
                />
                <Input
                  size="sm"
                  label={t.funAboutYou}
                  hint={funFactHint}
                  labelRight={`${flow.selfFunFact.length}/${FUN_FACT_MAX}`}
                  value={flow.selfFunFact}
                  onChangeText={(v) => flow.set({ selfFunFact: v })}
                  placeholder={t.funPlaceholder}
                  maxLength={FUN_FACT_MAX}
                />
                <FunFactIdeas value={flow.selfFunFact} onChange={(v) => flow.set({ selfFunFact: v })} />
              </Animated.View>
            ) : (
              <Animated.View key="other" entering={enterUp(0)} style={{ gap: 12 }}>
                <Input
                  size="sm"
                  label={t.nicknameLabel}
                  hint={nameHint}
                  value={flow.recipientName}
                  onChangeText={(v) => flow.set({ recipientName: v })}
                  placeholder={t.nicknamePlaceholder}
                  autoCapitalize="words"
                  maxLength={20}
                />
                <Input
                  size="sm"
                  label={t.from}
                  hint={nameHint}
                  value={flow.senderName}
                  onChangeText={(v) => flow.set({ senderName: v })}
                  placeholder={t.yourName}
                  autoCapitalize="words"
                  maxLength={20}
                />
                <Input
                  size="sm"
                  label={t.funAboutThem}
                  hint={funFactHint}
                  labelRight={`${flow.funFact.length}/${FUN_FACT_MAX}`}
                  value={flow.funFact}
                  onChangeText={(v) => flow.set({ funFact: v })}
                  placeholder={t.funPlaceholder}
                  maxLength={FUN_FACT_MAX}
                />
                <FunFactIdeas value={flow.funFact} onChange={(v) => flow.set({ funFact: v })} />
              </Animated.View>
            )}
            {(tpl?.songMode ?? 'ai') === 'ai' ? (
              <View style={styles.tip}>
                <Icon name="sparkle" size={14} color={colors.gold} />
                <AppText variant="caption" color="muted" style={{ flex: 1 }}>
                  {t.lyricsTip}
                </AppText>
              </View>
            ) : null}
          </GlassCard>
        </Animated.View>

        {/* The user's own date: only for templates whose video shows a date */}
        {needsDate ? (
          <Animated.View entering={enterUp(stagger(4))}>
            <GlassCard padding={CARD_PAD} rounded={radius.xl} style={{ gap: 12 }}>
              <CardHeader icon={copy.icon} title={copy.title} iconColor={colors.gold} />
              <BirthdayPicker
                compact
                kind={kind}
                forSelf={forSelf}
                day={flow.birthDay}
                month={flow.birthMonth}
                year={flow.birthYear}
                withYear={needsYear}
                onChange={(d, m, y) => flow.set({ birthDay: d, birthMonth: m, birthYear: y, dateAutoFilled: false })}
              />
              {forSelf ? (
                <View style={styles.rememberRow}>
                  <AppText variant="bodySm" color="textSecondary" style={{ flex: 1 }}>
                    {t.rememberDate}
                  </AppText>
                  <Toggle label={t.rememberDate} value={flow.saveMyDate} onChange={(v) => flow.set({ saveMyDate: v })} />
                </View>
              ) : null}
              <AppText variant="caption" color="faint">
                {t.dateNote(copy.what)}
              </AppText>
            </GlassCard>
          </Animated.View>
        ) : null}
      </View>

      <WhoForSheet
        visible={sheetVisible}
        occasion={flow.occasion}
        value={flow.forWhom}
        required={flow.forWhom === null}
        onChoose={choose}
        onClose={closeSheet}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  pad: { paddingHorizontal: screenPadding, gap: 12 },
  cardHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  cardIcon: { width: 26, height: 26, borderRadius: radius.sm, backgroundColor: colors.glassStrong, alignItems: 'center', justifyContent: 'center' },
  tile: { position: 'absolute', borderRadius: radius.md + 2, overflow: 'hidden', backgroundColor: colors.surfaceRaised },
  tileLoading: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.surfaceRaised },
  coverShade: { position: 'absolute', left: 0, right: 0, bottom: 0, height: '40%' },
  coverBadge: { position: 'absolute', left: 8, bottom: 8 },
  remove: { position: 'absolute', top: 6, right: 6, width: 20, height: 20, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.6)', alignItems: 'center', justifyContent: 'center' },
  add: {
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    borderRadius: radius.md + 2,
    backgroundColor: colors.glassSoft,
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: colors.borderStrong,
  },
  addBusy: { borderStyle: 'solid', borderColor: 'rgba(255,77,141,0.4)', backgroundColor: 'rgba(255,77,141,0.06)' },
  addIcon: { width: 28, height: 28, borderRadius: 14, backgroundColor: colors.glassStrong, alignItems: 'center', justifyContent: 'center' },
  addIconBig: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', marginBottom: 4 },
  segments: { flexDirection: 'row', gap: 4 },
  segment: { flex: 1, height: 4, borderRadius: radius.pill },
  segmentNeeded: { borderWidth: 1, borderColor: 'rgba(255,77,141,0.45)' },
  segmentOptional: { backgroundColor: colors.glassStrong },
  statusRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  tip: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  ideas: { gap: 8, marginTop: -4 },
  ideaOff: { opacity: 0.35 },
  rememberRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  missing: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, paddingHorizontal: spacing.sm },
});
