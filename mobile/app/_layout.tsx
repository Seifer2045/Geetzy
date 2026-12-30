import { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import * as SplashScreen from 'expo-splash-screen';
import {
  useFonts,
  Inter_400Regular,
  Inter_500Medium,
  Inter_600SemiBold,
  Inter_700Bold,
  Inter_800ExtraBold,
} from '@expo-google-fonts/inter';
import { Baloo2_700Bold, Baloo2_800ExtraBold } from '@expo-google-fonts/baloo-2';
import {
  NotoSansDevanagari_400Regular,
  NotoSansDevanagari_500Medium,
  NotoSansDevanagari_600SemiBold,
  NotoSansDevanagari_700Bold,
  NotoSansDevanagari_800ExtraBold,
} from '@expo-google-fonts/noto-sans-devanagari';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { KeyboardProvider } from 'react-native-keyboard-controller';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { persistOptions, prefetchCatalogue, queryClient } from '@/api/cache';
import { AlertHost, AnimatedSplash } from '@/components';
import { setupNotifications } from '@/notifications/push';
import { initAuth } from '@/store/auth';
import { useSettings } from '@/store/settings';
import { colors } from '@/theme';

void SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [fontsLoaded] = useFonts({
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
    Inter_800ExtraBold,
    // Display face for question titles (song steps): warm, rounded, made in India (Ek Type).
    Baloo2_700Bold,
    Baloo2_800ExtraBold,
    // App language हिन्दी: Inter has no Devanagari, AppText swaps to these (same weights).
    NotoSansDevanagari_400Regular,
    NotoSansDevanagari_500Medium,
    NotoSansDevanagari_600SemiBold,
    NotoSansDevanagari_700Bold,
    NotoSansDevanagari_800ExtraBold,
  });
  // The saved app language is read before the first screen draws (no English flash for Hindi users).
  const settingsReady = useSettings((s) => s.hydrated);
  const ready = fontsLoaded && settingsReady;
  const [showSplash, setShowSplash] = useState(true);

  // The native splash is plain #0A0A0F (no logo): it hides once the animated splash has laid out on top of the
  // same colour, then the G draws itself. If the animated splash is already gone, hide straight away.
  const hideNative = useCallback(() => void SplashScreen.hideAsync(), []);
  useEffect(() => {
    if (ready && !showSplash) hideNative();
  }, [ready, showSplash, hideNative]);

  useEffect(() => initAuth(), []);
  // Pushes: banner while the app is open, a tap opens its screen; any push refreshes the inbox (bell dot).
  useEffect(() => setupNotifications(() => void queryClient.invalidateQueries({ queryKey: ['notifications'] })), []);

  const onSplashDone = useCallback(() => setShowSplash(false), []);

  if (!ready) return null;

  return (
    <GestureHandlerRootView style={{ flex: 1, backgroundColor: colors.bg }}>
      <SafeAreaProvider>
        <KeyboardProvider>
          {/* The catalogue saved on the phone shows at once; then it refreshes in the background. */}
          <PersistQueryClientProvider client={queryClient} persistOptions={persistOptions} onSuccess={prefetchCatalogue}>
            <StatusBar style="light" />
            <View style={{ flex: 1 }}>
              <Stack
                screenOptions={{
                  headerShown: false,
                  contentStyle: { backgroundColor: colors.bg },
                  animation: 'slide_from_right',
                }}
              >
                <Stack.Screen name="index" options={{ animation: 'none' }} />
                <Stack.Screen name="(auth)" options={{ animation: 'fade' }} />
                <Stack.Screen name="(tabs)" options={{ animation: 'fade' }} />
                <Stack.Screen name="onboarding" options={{ animation: 'fade', gestureEnabled: false }} />
                <Stack.Screen name="create" />
                <Stack.Screen name="notifications" />
                <Stack.Screen name="plan" options={{ animation: 'slide_from_bottom', gestureEnabled: false }} />
              </Stack>
              {showSplash ? <AnimatedSplash onDone={onSplashDone} onReady={hideNative} /> : null}
            </View>
            <AlertHost />
          </PersistQueryClientProvider>
        </KeyboardProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
