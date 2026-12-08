/**
 * Auth state for the SPA (FR-01, FR-03, FR-04). Restores the session from the stored token on
 * mount, exposes login/signup/logout, and drops to "logged out" when the API rejects the token.
 */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import * as client from "../api/client";
import type { LoginRequest, SignupRequest, User } from "../api/client";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (payload: LoginRequest) => Promise<void>;
  signup: (payload: SignupRequest) => Promise<void>;
  logout: () => void;
  setUser: (user: User) => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(() => client.getToken() !== null);

  useEffect(() => {
    if (!client.getToken()) return;
    let cancelled = false;
    client
      .getMe()
      .then((me) => {
        if (!cancelled) setUser(me);
      })
      .catch(() => {
        // 401 already cleared the token; any other failure also means "not signed in".
        if (!cancelled) setUser(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => client.onUnauthorized(() => setUser(null)), []);

  const login = useCallback(async (payload: LoginRequest) => {
    const result = await client.login(payload);
    setUser(result.user);
  }, []);

  const signup = useCallback(async (payload: SignupRequest) => {
    const result = await client.signup(payload);
    setUser(result.user);
  }, []);

  const logout = useCallback(() => {
    client.clearToken();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, logout, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
