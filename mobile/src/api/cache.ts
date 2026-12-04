import AsyncStorage from '@react-native-async-storage/async-storage';
import { QueryClient, type Query } from '@tanstack/react-query';
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister';
import type { PersistQueryClientOptions } from '@tanstack/react-query-persist-client';
import { env } from '@/config/env';
import { api } from './client';
import { CATALOGUE_STALE_MS, queryKeys } from './hooks';

export const queryClient = new QueryClient({
  // gcTime 24 h: kept queries must outlive the time the app is closed, or the saved copy would be thrown away.
  defaultOptions: { queries: { staleTime: 60_000, gcTime: 24 * 60 * 60_000, retry: 1 } },
});

/** Only the public catalogue is saved on the phone (no personal data, and no signed links that expire). */
const SAVED = new Set(['templates', 'home', 'categories']);

export const persistOptions: Omit<PersistQueryClientOptions, 'queryClient'> = {
  persister: createAsyncStoragePersister({ storage: AsyncStorage, key: 'geetzy.query-cache', throttleTime: 2000 }),
  maxAge: 24 * 60 * 60_000,
  // A new app build or a mock/real switch starts with an empty cache (the data shape may have changed).
  buster: `v1-${env.useMock ? 'mock' : env.apiUrl}`,
  dehydrateOptions: {
    shouldDehydrateQuery: (q: Query) => q.state.status === 'success' && SAVED.has(String(q.queryKey[0])),
  },
};

/**
 * Starts the catalogue requests at launch (during the splash), all at once, so Home and Explore have their data
 * before they open. Fresh data (from the saved copy) is not fetched again.
 */
export function prefetchCatalogue() {
  const opts = { staleTime: CATALOGUE_STALE_MS };
  void queryClient.prefetchQuery({ queryKey: queryKeys.templates({}), queryFn: () => api.listTemplates({}), ...opts });
  void queryClient.prefetchQuery({ queryKey: queryKeys.home, queryFn: () => api.home(), ...opts });
  void queryClient.prefetchQuery({ queryKey: queryKeys.categories(), queryFn: () => api.listCategories(), ...opts });
}
