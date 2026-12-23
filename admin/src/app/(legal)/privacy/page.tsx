import { LegalPage, legalMetadata, type LegalSearch } from '@/components/legal/LegalPage';

// Public (no login): excluded from the auth redirect in src/middleware.ts. Play Console's privacy policy URL.
export const generateMetadata = ({ searchParams }: { searchParams: LegalSearch }) => legalMetadata('privacy', searchParams);

export default function PrivacyPage({ searchParams }: { searchParams: LegalSearch }) {
  return <LegalPage docKey="privacy" searchParams={searchParams} />;
}
