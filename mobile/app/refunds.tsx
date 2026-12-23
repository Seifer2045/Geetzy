import { LegalWebView } from '@/components';
import { refunds } from '@/content/legal';
import { refundsHi } from '@/content/legal.hi';

/** Refund & Cancellation Policy: the public web page /refunds (same text, offline copy as the fallback). */
export default function Refunds() {
  return <LegalWebView doc="refunds" fallback={refunds} fallbackHi={refundsHi} />;
}
