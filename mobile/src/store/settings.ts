import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

/** The language of the app's screens. Not the song language (`Language` in api/types.ts). */
export type AppLanguage = 'en' | 'hi';

type SettingsState = {
  appLanguage: AppLanguage;
  /** True once the saved settings are read from the phone (the first screen waits for it: no English flash). */
  hydrated: boolean;
  setAppLanguage: (lang: AppLanguage) => void;
  /** Users who finished onboarding on this phone: they open Home at once, without waiting for /me. */
  onboardedUsers: string[];
  markOnboarded: (userId: string) => void;
};

/** Phone settings. Saved on the phone, kept on sign-out (a choice made on the login screen survives). */
export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      appLanguage: 'en',
      hydrated: false,
      setAppLanguage: (appLanguage) => set({ appLanguage }),
      onboardedUsers: [],
      markOnboarded: (userId) =>
        set((s) => (!userId || s.onboardedUsers.includes(userId) ? s : { onboardedUsers: [...s.onboardedUsers, userId].slice(-20) })),
    }),
    {
      name: 'settings',
      storage: createJSONStorage(() => AsyncStorage),
      partialize: (s) => ({ appLanguage: s.appLanguage, onboardedUsers: s.onboardedUsers }),
      onRehydrateStorage: () => () => useSettings.setState({ hydrated: true }),
    },
  ),
);
