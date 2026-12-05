import AsyncStorage from '@react-native-async-storage/async-storage';
import type { User as SupabaseUser } from '@supabase/supabase-js';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { httpApi } from '@/api/http';
import { mockApi } from '@/api/mock';
import type { User } from '@/api/types';
import { signInWithGoogleNative, signOutGoogle } from '@/auth/google';
import { getSupabase } from '@/auth/supabase';
import { env } from '@/config/env';
import { getT } from '@/i18n';
import { unregisterDevice } from '@/notifications/push';

type AuthState = {
  user: User | null;
  /** True once we know if someone is signed in (saved session restored). */
  hydrated: boolean;
  /** Returns false if the user closed the Google account picker. */
  signInWithGoogle: () => Promise<boolean>;
  /**
   * Only the test number (`auth/phone.ts`) works until there is an SMS provider. `phone` = the 10 digits after +91.
   * Throws with a message to show (other number, wrong code, network).
   */
  signInWithPhone: (phone: string, otp: string) => Promise<void>;
  signOut: () => Promise<void>;
};

const demoUser = (phone: string | null): User => ({
  id: 'USR-1',
  name: 'Rahul Sharma',
  email: 'rahul.sharma@gmail.com',
  phone,
});

const toUser = (u: SupabaseUser): User => ({
  id: u.id,
  name: u.user_metadata.full_name ?? u.user_metadata.name ?? u.email?.split('@')[0] ?? getT().errors.friend,
  email: u.email ?? '',
  phone: u.phone || null,
});

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      hydrated: false,

      signInWithGoogle: async () => {
        if (!env.realAuth) {
          await wait(700);
          set({ user: demoUser(null) });
          return true;
        }
        const supabaseUser = await signInWithGoogleNative();
        if (!supabaseUser) return false;
        set({ user: toUser(supabaseUser) });
        return true;
      },

      signInWithPhone: async (phone, otp) => {
        const input = { phone: `+91${phone}`, otp };
        if (!env.realAuth) {
          await mockApi.phoneLogin(input);
          set({ user: demoUser(input.phone) });
          return;
        }
        // The server checks the number + code and gives a one-time token; verifyOtp turns it into a real session.
        const { tokenHash, type } = await httpApi.phoneLogin(input);
        const { data, error } = await getSupabase().auth.verifyOtp({ token_hash: tokenHash, type });
        if (error || !data.user) throw new Error(error?.message ?? getT().auth.signInFailed);
        set({ user: toUser(data.user) });
      },

      signOut: async () => {
        // While the session still exists (the call needs it): this phone stops getting the user's pushes. Max 3 s.
        await Promise.race([unregisterDevice(), wait(3000)]);
        set({ user: null });
        if (!env.realAuth) return;
        await Promise.all([getSupabase().auth.signOut(), signOutGoogle()]);
      },
    }),
    {
      name: 'auth',
      storage: createJSONStorage(() => AsyncStorage),
      // With real auth, Supabase saves the session itself. We only save the demo user.
      partialize: (s) => (env.realAuth ? {} : { user: s.user }),
      onRehydrateStorage: () => () => {
        if (!env.realAuth) useAuthStore.setState({ hydrated: true });
      },
    },
  ),
);

/** Call once at app start. Keeps `user` in sync with the Supabase session. Returns a cleanup function. */
export const initAuth = (): (() => void) => {
  if (!env.realAuth) return () => undefined;

  const { data } = getSupabase().auth.onAuthStateChange((event, session) => {
    useAuthStore.setState({ user: session ? toUser(session.user) : null });
    if (event === 'INITIAL_SESSION') useAuthStore.setState({ hydrated: true });
  });
  return () => data.subscription.unsubscribe();
};
