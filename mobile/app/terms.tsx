import { LegalWebView } from '@/components';
import { terms } from '@/content/legal';
import { termsHi } from '@/content/legal.hi';

// The public page brand.webUrl/terms (admin/src/components/legal); the bundled text is the offline fallback.
export default function Terms() {
  return <LegalWebView doc="terms" fallback={terms} fallbackHi={termsHi} />;
}
