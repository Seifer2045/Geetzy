'use server';

import { redirect } from 'next/navigation';
import { db } from '@/lib/supabase/admin';
import { sessionClient } from '@/lib/supabase/server';

export type LoginState = { error?: string };

export async function login(_prev: LoginState, form: FormData): Promise<LoginState> {
  const email = String(form.get('email') ?? '').trim();
  const password = String(form.get('password') ?? '');
  if (!email || !password) return { error: 'Enter email and password.' };

  const supabase = await sessionClient();
  const { data, error } = await supabase.auth.signInWithPassword({ email: email.toLowerCase(), password });
  // One message for every failure: it must not tell a stranger whether the email exists or the password was right.
  const failed = { error: 'Wrong email or password, or this account has no admin access.' };
  if (error || !data.user) {
    // Details stay in the server log (lengths only, never the password) so a stray space or autofill can be spotted.
    console.error('admin login failed', { status: error?.status, code: error?.code, message: error?.message, emailLen: email.length, passwordLen: password.length });
    return failed;
  }

  const { data: admin } = await db().from('admins').select('role').eq('user_id', data.user.id).maybeSingle();
  if (!admin) {
    await supabase.auth.signOut();
    console.error('admin login refused: not in admins', { userId: data.user.id });
    return failed;
  }
  redirect('/');
}

export async function logout() {
  const supabase = await sessionClient();
  await supabase.auth.signOut();
  redirect('/login');
}
