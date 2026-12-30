import { requireAdmin } from '@/lib/auth';
import { TemplateList } from '@/components/TemplateList';

export default async function TemplatesPage({ searchParams }: { searchParams: Promise<{ cat?: string }> }) {
  await requireAdmin();
  return <TemplateList cat={(await searchParams).cat} />;
}
