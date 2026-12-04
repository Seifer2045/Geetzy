import { useEffect } from 'react';
import { Redirect, Tabs } from 'expo-router';
import { View } from 'react-native';
import { useOnboardingGate, useSyncAppLanguage } from '@/api/hooks';
import { PopupHost, PushPrompt, TabBar } from '@/components';
import { useT } from '@/i18n';
import { takePendingRoute } from '@/notifications/push';
import { useAuthStore } from '@/store/auth';
import { colors } from '@/theme';

export default function TabsLayout() {
  const user = useAuthStore((s) => s.user);
  const t = useT();
  const gate = useOnboardingGate();
  useSyncAppLanguage();
  // A notification tapped while the app was closed opens its screen once the tabs are here (after onboarding).
  useEffect(() => {
    if (user && gate === 'ready') takePendingRoute();
  }, [user, gate]);
  if (!user) return <Redirect href="/(auth)/login" />;
  // First sign-in (and existing users once): name, date of birth, language. Waits for /me only on a new phone.
  if (gate === 'onboard') return <Redirect href="/onboarding" />;
  if (gate === 'wait') return <View style={{ flex: 1, backgroundColor: colors.bg }} />;
  return (
    <>
      <Tabs
        tabBar={(props) => <TabBar {...props} />}
        screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: colors.bg } }}
      >
        <Tabs.Screen name="index" options={{ title: t.components.tabs.home }} />
        <Tabs.Screen name="explore" options={{ title: t.components.tabs.explore }} />
        <Tabs.Screen name="library" options={{ title: t.components.tabs.library }} />
        <Tabs.Screen name="profile" options={{ title: t.components.tabs.profile }} />
      </Tabs>
      <PopupHost />
      <PushPrompt />
    </>
  );
}
