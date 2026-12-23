import { createServerClient, type CookieOptions } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

type CookieToSet = { name: string; value: string; options: CookieOptions };

// Refreshes the session cookie and keeps logged-out visitors on /login.
// The admin-role check happens in requireAdmin()/assertAdmin() (needs the DB, so not in the edge runtime).
export async function middleware(req: NextRequest) {
  let res = NextResponse.next({ request: req });
  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll: () => req.cookies.getAll(),
        setAll: (list: CookieToSet[]) => {
          list.forEach(({ name, value }) => req.cookies.set(name, value));
          res = NextResponse.next({ request: req });
          list.forEach(({ name, value, options }) => res.cookies.set(name, value, options));
        },
      },
    },
  );
  // getClaims() checks the token's signature locally (keys cached across requests) and refreshes an expired session.
  // getUser() asked the Supabase Auth server on EVERY request, page loads and button clicks alike.
  const { data } = await supabase.auth.getClaims();
  const signedIn = !!data?.claims?.sub;
  const onLogin = req.nextUrl.pathname === '/login';
  if (!signedIn && !onLogin) {
    const url = req.nextUrl.clone();
    url.pathname = '/login';
    url.search = '';
    return NextResponse.redirect(url);
  }
  // A signed-in account that is not an admin is sent to /login?denied=1 (by requireAdmin): let it stay there,
  // otherwise /login → / → /login loops forever.
  if (signedIn && onLogin && !req.nextUrl.searchParams.has('denied')) {
    const url = req.nextUrl.clone();
    url.pathname = '/';
    url.search = '';
    return NextResponse.redirect(url);
  }
  return res;
}

// /terms, /privacy, /refunds and /delete-account are PUBLIC (Play Console privacy + delete-account URLs, the app's WebView): the middleware never runs for them.
export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico|icon.svg|terms(?:/|$)|privacy(?:/|$)|refunds(?:/|$)|delete-account(?:/|$)).*)'],
};
