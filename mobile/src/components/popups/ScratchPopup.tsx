import { useState } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import Animated, { FadeIn, useReducedMotion } from 'react-native-reanimated';
import Svg, { Circle, Defs, RadialGradient, Stop } from 'react-native-svg';
import type { Popup, Reward, ScratchResult } from '@/api/types';
import { brand } from '@/config/brand';
import { useT, type Messages } from '@/i18n';
import { colors, fonts, gradients, radius, spacing } from '@/theme';
import { shortDate } from '@/utils/format';
import { AppText } from '../AppText';
import { Button } from '../Button';
import { Icon } from '../Icon';
import { Lottie } from '../Lottie';
import { popupCardWidth, POPUP_WIDTH } from './PopupShell';
import { ScratchCard } from './ScratchCard';

type Props = {
  popup: Popup;
  /** Asks the server; the same answer comes back every time for this user. */
  scratch: () => Promise<ScratchResult>;
  /** "Make a video now" / "Use it now". */
  onUse: () => void;
  onDone: () => void;
};

const CARD_W = POPUP_WIDTH - 48;
const CARD_H = 196;

export const prizeTitle = (r: Reward, t: Messages['popups']) =>
  r.kind === 'credit'
    ? t.prize.freeVideos(r.credits)
    : r.percentOff
      ? r.percentOff >= 100 ? t.prize.freeVideo : t.prize.percentOff(r.percentOff)
      : t.prize.amountOff(r.amountOff);

/**
 * Scratch card pop-up (Desigma N4 → N5 won / N6 no luck). The first touch asks the server, so the result is already known
 * under the coating; once enough is scratched the prize shows with a burst. A card scratched before opens revealed.
 */
export const ScratchPopup = ({ popup, scratch, onUse, onDone }: Props) => {
  const all = useT();
  const t = all.popups;
  const reduceMotion = useReducedMotion();
  // The card fits the pop-up's real inner width (narrow phones), keeping its shape.
  const cardW = Math.min(CARD_W, popupCardWidth(useWindowDimensions().width) - spacing.xxl * 2);
  const cardH = Math.round((CARD_H * cardW) / CARD_W);
  const info = popup.scratch;
  const known = info && info.state !== 'new' ? { won: info.state === 'won', reward: info.reward } : null;
  const [result, setResult] = useState<ScratchResult | null>(known);
  const [revealed, setRevealed] = useState(Boolean(known));
  const [failed, setFailed] = useState(false);

  const start = () => {
    setFailed(false);
    scratch()
      .then(setResult)
      .catch(() => setFailed(true));
  };

  const won = revealed && result?.won && result.reward;
  const lost = revealed && result && !result.won;

  const eyebrow = revealed ? t.scratchCard : t.fromApp(brand.name);
  const title = won ? t.youWon : lost ? t.notThisTime : popup.title;
  const sub = revealed ? null : popup.body || t.scratchToSee;

  return (
    <View style={styles.body}>
      <AppText variant="label" color="pinkSoft" align="center" style={styles.eyebrow}>
        {eyebrow}
      </AppText>
      <AppText variant="h3" align="center" style={styles.title} accessibilityRole="header">
        {title}
      </AppText>
      {sub ? (
        <AppText variant="bodySm" color="muted" align="center" style={styles.sub}>
          {sub}
        </AppText>
      ) : null}

      <View style={[styles.cardSlot, { width: cardW, height: cardH }]}>
        <ScratchCard
          width={cardW}
          height={cardH}
          revealed={Boolean(known)}
          onStart={start}
          onRevealed={() => setRevealed(true)}
        >
          {failed ? (
            <View style={styles.center}>
              <Icon name="alertCircle" size={26} color={colors.danger} />
              <AppText variant="bodySm" color="muted" align="center" style={{ marginTop: spacing.sm }}>
                {t.openFailed}
              </AppText>
            </View>
          ) : result ? (
            <PrizeFace result={result} />
          ) : null}
        </ScratchCard>
        {won && !reduceMotion ? (
          <View style={styles.burst} pointerEvents="none">
            <Lottie name="success" loop={false} style={StyleSheet.absoluteFill} />
            <Lottie name="confetti" loop={false} style={StyleSheet.absoluteFill} />
          </View>
        ) : null}
      </View>

      {!revealed ? (
        <View style={styles.meta}>
          {popup.endsAt ? (
            <AppText variant="caption" color="faint" align="center">
              {t.validTill(shortDate(popup.endsAt))}
            </AppText>
          ) : null}
          {info?.prizeHint ? (
            <AppText variant="caption" color="muted" align="center">
              {info.prizeHint}
            </AppText>
          ) : null}
        </View>
      ) : (
        <Animated.View entering={reduceMotion ? undefined : FadeIn.duration(300)} style={styles.after}>
          <AppText variant="bodySm" color="muted" align="center">
            {won
              ? result?.reward?.kind === 'credit'
                ? t.creditUsed
                : t.discountUsed
              : t.keepOn}
          </AppText>
          {won ? (
            <Button label={result?.reward?.kind === 'credit' ? t.makeVideoNow : popup.ctaLabel || t.useItNow} onPress={onUse} />
          ) : (
            <Button label={t.gotIt} variant="glass" onPress={onDone} />
          )}
        </Animated.View>
      )}
      {failed && !revealed ? (
        <Button label={all.common.tryAgain} variant="glass" onPress={start} style={{ marginTop: spacing.md }} />
      ) : null}
    </View>
  );
};

const PrizeFace = ({ result }: { result: ScratchResult }) => {
  const t = useT().popups;
  if (!result.won || !result.reward) {
    return (
      <View style={styles.center}>
        <View style={styles.loseRing}>
          <Icon name="heart" size={34} color={colors.muted} />
        </View>
        <AppText variant="title" align="center" style={{ marginTop: spacing.md }}>
          {t.betterLuck}
        </AppText>
      </View>
    );
  }
  const r = result.reward;
  return (
    <View style={[styles.center, styles.winFace]}>
      <View style={styles.glowWrap} pointerEvents="none">
        <Svg width={150} height={150}>
          <Defs>
            <RadialGradient id="prizeGlow" cx="50%" cy="50%" rx="50%" ry="50%">
              <Stop offset="0" stopColor={colors.gold} stopOpacity={0.4} />
              <Stop offset="1" stopColor={colors.gold} stopOpacity={0} />
            </RadialGradient>
          </Defs>
          <Circle cx={75} cy={75} r={75} fill="url(#prizeGlow)" />
          <Circle cx={75} cy={75} r={66} stroke={colors.gold} strokeOpacity={0.45} strokeWidth={1.5} fill="none" />
        </Svg>
      </View>
      <AppText variant="h2" align="center" style={styles.prizeText} numberOfLines={2} adjustsFontSizeToFit minimumFontScale={0.7}>
        {prizeTitle(r, t)}
      </AppText>
      <AppText variant="caption" color="textSecondary" align="center" style={styles.prizeSub} maxScale={1.15}>
        {r.kind === 'credit' ? t.addedToAccount : t.onNextVideo(shortDate(r.expiresAt))}
      </AppText>
    </View>
  );
};

const styles = StyleSheet.create({
  body: { paddingHorizontal: spacing.xxl, paddingTop: spacing.xxl + 2, paddingBottom: spacing.xxl, alignItems: 'center' },
  eyebrow: { fontSize: 12 },
  title: { marginTop: spacing.xs, fontFamily: fonts.extrabold, fontSize: 22, lineHeight: 28 },
  sub: { marginTop: spacing.xs },
  cardSlot: { marginTop: spacing.lg },
  burst: { position: 'absolute', left: -40, right: -40, top: -60, bottom: -60 },
  center: { flex: 1, alignSelf: 'stretch', alignItems: 'center', justifyContent: 'center', paddingHorizontal: spacing.lg },
  winFace: { backgroundColor: gradients.player[0], borderRadius: radius.xl, borderWidth: 1, borderColor: 'rgba(255,200,87,0.45)' },
  glowWrap: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  prizeText: { color: colors.gold, fontFamily: fonts.extrabold, maxWidth: 170 },
  // In the normal flow (not pinned to the bottom), so it can never sit on the prize text.
  prizeSub: { marginTop: spacing.sm },
  loseRing: {
    width: 84,
    height: 84,
    borderRadius: 42,
    backgroundColor: colors.glassSoft,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    alignItems: 'center',
    justifyContent: 'center',
  },
  meta: { marginTop: spacing.lg, gap: 4, alignItems: 'center' },
  after: { marginTop: spacing.lg, gap: spacing.lg, alignSelf: 'stretch' },
});
