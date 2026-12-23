import { LegalPage, legalMetadata, type LegalSearch } from '@/components/legal/LegalPage';

// Public (no login): excluded from the auth redirect in src/middleware.ts.
export const generateMetadata = ({ searchParams }: { searchParams: LegalSearch }) => legalMetadata('refunds', searchParams);

export default function RefundsPage({ searchParams }: { searchParams: LegalSearch }) {
  return <LegalPage docKey="refunds" searchParams={searchParams} />;
}
