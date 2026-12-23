import { LegalPage, legalMetadata, type LegalSearch } from '@/components/legal/LegalPage';

// Public (no login): excluded from the auth redirect in src/middleware.ts.
export const generateMetadata = ({ searchParams }: { searchParams: LegalSearch }) => legalMetadata('terms', searchParams);

export default function TermsPage({ searchParams }: { searchParams: LegalSearch }) {
  return <LegalPage docKey="terms" searchParams={searchParams} />;
}
