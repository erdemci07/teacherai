'use client';
import { createContext, useContext, useEffect, useState } from 'react';
import type { User } from 'firebase/auth';
import { onAuthStateChanged, signInAnonymously, signOut } from 'firebase/auth';
import { getFirebaseAuth, firebaseConfigured } from '../lib/firebase';

type Context = {
  user: User | null;
  loading: boolean;
  authError: string | null;
  logout: () => Promise<void>;
  token: () => Promise<string | null>;
};
const AuthContext = createContext<Context | null>(null);

// RELEASE-MATH-V1 §4.2: Playwright derlemesi (NEXT_PUBLIC_E2E_AUTH=fake) sahte bir oturumla açılır. Değer derleme anında
// gömülür; production derlemesinde tanımsızdır ve dağıtım planı bu değişkenle yapılan derlemeyi reddeder.
const E2E_AUTH = process.env.NEXT_PUBLIC_E2E_AUTH === 'fake';
const E2E_USER = { uid: 'e2e-user', email: null, displayName: 'E2E', getIdToken: async () => 'e2e-token' } as unknown as User;

function anonymousAuthError(error: unknown): string {
  const code = error instanceof Error && 'code' in error && typeof error.code === 'string'
    ? error.code
    : undefined;
  return code === 'auth/operation-not-allowed'
    ? 'Misafir oturumu kapalı. Firebase Authentication ayarlarından Anonymous girişini etkinleştirin.'
    : 'Misafir oturumu başlatılamadı. Firebase yapılandırmasını kontrol edin.';
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(E2E_AUTH ? E2E_USER : null);
  const [loading, setLoading] = useState(firebaseConfigured && !E2E_AUTH);
  const [authError, setAuthError] = useState<string | null>(
    !firebaseConfigured && !E2E_AUTH ? 'Firebase yapılandırması bulunamadı.' : null,
  );

  useEffect(() => {
    if (E2E_AUTH) return;
    if (!firebaseConfigured) {
      return;
    }

    const auth = getFirebaseAuth();
    let guestSignInPending = false;
    const unsubscribe = onAuthStateChanged(auth, currentUser => {
      if (currentUser) {
        setUser(currentUser);
        setAuthError(null);
        setLoading(false);
        return;
      }

      setUser(null);
      if (guestSignInPending) return;
      guestSignInPending = true;
      setLoading(true);
      void signInAnonymously(auth)
        .then(credential => {
          setUser(credential.user);
          setAuthError(null);
        })
        .catch((error: unknown) => setAuthError(anonymousAuthError(error)))
        .finally(() => {
          guestSignInPending = false;
          setLoading(false);
        });
    });
    return unsubscribe;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authError,
        logout: () => E2E_AUTH ? Promise.resolve() : signOut(getFirebaseAuth()),
        token: () => user ? user.getIdToken() : Promise.resolve(null),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('AuthProvider gerekli');
  return value;
}

export async function currentToken() {
  if (!firebaseConfigured) return null;
  return getFirebaseAuth().currentUser?.getIdToken() ?? null;
}
