import { useEffect, useRef, useState, type ComponentType, type Ref } from 'react';
import { BackHandler, Linking, PixelRatio, StyleSheet, TurboModuleRegistry, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { WebView as WebViewType, WebViewProps } from 'react-native-webview';
import { brand, legalUrl, type LegalDocKey } from '@/config/brand';
import type { LegalDoc } from '@/content/legal';
import { useAppLanguage } from '@/i18n';
import { useAuthStore } from '@/store/auth';
import { colors, FONT_CAP_TEXT, spacing } from '@/theme';
import { openSupport } from '@/utils/support';
import { LoadingView } from './brand';
import { LegalDocView } from './LegalDocView';
import { TopBar } from './TopBar';

// Lazy: an old dev build (or Expo Go) without the native module falls back to the bundled text.
// Checked first: the package's own import calls TurboModuleRegistry.getEnforcing, which throws when it is missing.
type WebViewComponent = ComponentType<WebViewProps & { ref?: Ref<WebViewType> }>;
let webViewModule: { WebView: WebViewComponent } | null | undefined;
const loadWebView = () => {
  if (webViewModule === undefined) {
    try {
      webViewModule = TurboModuleRegistry.get('RNCWebViewModule')
        ? (require('react-native-webview') as { WebView: WebViewComponent })
        : null;
    } catch {
      webViewModule = null;
    }
  }
  return webViewModule?.WebView ?? null;
};

/** No page after this long = show the saved copy instead of a loader forever (very slow network). */
const LOAD_TIMEOUT_MS = 15000;

const webHost = brand.webUrl.replace(/^https?:\/\//, '').split('/')[0];
const isOwnSite = (url: string) => {
  const m = /^https?:\/\/([^/?#]+)/i.exec(url);
  return !!m && m[1] === webHost;
};

/** Our public legal pages. Anything else on our site (e.g. the admin login, when a page is not public yet) is
 *  never shown in the app: the screen switches to the built-in copy instead. */
const LEGAL_PATHS: readonly LegalDocKey[] = ['terms', 'privacy', 'refunds'];
const isLegalPage = (url: string) => {
  const m = /^https?:\/\/[^/?#]+\/([^/?#]*)/i.exec(url);
  return !!m && (LEGAL_PATHS as readonly string[]).includes(m[1] ?? '');
};

type Props = {
  doc: LegalDocKey;
  /** The same text bundled in the app: shown offline, on a server error, or without the WebView module. */
  fallback: LegalDoc;
  fallbackHi?: LegalDoc;
};

/**
 * Terms / Privacy from the public website (`brand.webUrl`/terms, /privacy, rendered by admin/src/components/legal),
 * in the app's language. Links to other sites open in the browser; "Email us" opens the support email with the
 * account details, like the rest of the app.
 */
export const LegalWebView = ({ doc, fallback, fallbackHi }: Props) => {
  const WebView = loadWebView();
  const lang = useAppLanguage();
  const user = useAuthStore((s) => s.user);
  const insets = useSafeAreaInsets();
  const ref = useRef<WebViewType>(null);
  const canGoBack = useRef(false);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  // Hardware back: back inside the page first (e.g. after "Read in English"), then leave the screen.
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (!canGoBack.current) return false;
      ref.current?.goBack();
      return true;
    });
    return () => sub.remove();
  }, []);

  useEffect(() => {
    if (loaded || failed) return;
    const timer = setTimeout(() => setFailed(true), LOAD_TIMEOUT_MS);
    return () => clearTimeout(timer);
  }, [loaded, failed]);

  if (!WebView || failed) {
    return <LegalDocView doc={fallback} hindi={fallbackHi} />;
  }

  const title = (lang === 'hi' && fallbackHi ? fallbackHi : fallback).title;

  const onShouldStart: WebViewProps['onShouldStartLoadWithRequest'] = ({ url }) => {
    if (url.startsWith('mailto:')) {
      void openSupport(user);
      return false;
    }
    if (url.startsWith('about:')) return true;
    if (isOwnSite(url)) {
      if (isLegalPage(url)) return true;
      setFailed(true);
      return false;
    }
    void Linking.openURL(url).catch(() => undefined);
    return false;
  };

  return (
    <View style={[styles.root, { paddingTop: insets.top + 8 }]}>
      <TopBar title={title} />
      <View style={styles.page}>
        <WebView
          ref={ref}
          source={{ uri: legalUrl(doc, lang) }}
          style={styles.web}
          containerStyle={styles.web}
          // Every URL reaches onShouldStart (the default list would hand mailto: to Linking itself).
          originWhitelist={['*']}
          onShouldStartLoadWithRequest={onShouldStart}
          onNavigationStateChange={(s) => {
            canGoBack.current = s.canGoBack;
            // A server redirect (e.g. to /login) can skip onShouldStart: check where we really are.
            if (isOwnSite(s.url) && !isLegalPage(s.url)) setFailed(true);
          }}
          onLoadEnd={() => setLoaded(true)}
          onError={() => setFailed(true)}
          onHttpError={(e) => {
            if (e.nativeEvent.statusCode >= 400) setFailed(true);
          }}
          // Same text-size rule as the app: follow the phone setting up to 1.3x.
          textZoom={Math.round(Math.min(PixelRatio.getFontScale(), FONT_CAP_TEXT) * 100)}
          setSupportMultipleWindows={false}
          allowsBackForwardNavigationGestures
          overScrollMode="never"
          showsHorizontalScrollIndicator={false}
        />
        {loaded ? null : <LoadingView fill style={StyleSheet.absoluteFill} />}
      </View>
      <View style={{ height: insets.bottom }} />
    </View>
  );
};

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  page: { flex: 1, marginTop: spacing.sm },
  web: { flex: 1, backgroundColor: colors.bg },
});
