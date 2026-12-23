import { Redirect } from 'expo-router';
import { useAuthStore } from '@/store/auth';
import { LoadingView } from '@/components';

export default function Index() {
  const hydrated = useAuthStore((s) => s.hydrated);
  const user = useAuthStore((s) => s.user);
  if (!hydrated) return <LoadingView fill />;
  return <Redirect href={user ? '/(tabs)' : '/(auth)/login'} />;
}
