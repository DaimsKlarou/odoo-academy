"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setCsrfToken, type User } from "@/lib/api";
import { uploadAvatar } from "@/lib/avatar";

type SessionState = {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName: string, photo?: Blob | null) => Promise<void>;
  logout: () => Promise<void>;
  setUser: (user: User) => void;
};

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Au chargement : récupère le jeton CSRF (session existante) puis le profil.
    (async () => {
      try {
        const { csrf_token } = await api<{ csrf_token: string }>("/auth/csrf");
        setCsrfToken(csrf_token);
        setUser(await api<User>("/me"));
      } catch {
        setUser(null);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  // Thème et animations choisis dans les réglages (le CSS lit data-theme et data-motion).
  useEffect(() => {
    const root = document.documentElement;
    if (user && user.theme !== "system") root.dataset.theme = user.theme;
    else delete root.dataset.theme;
    if (user?.reduced_motion) root.dataset.motion = "reduite";
    else delete root.dataset.motion;
  }, [user]);

  const login = useCallback(async (email: string, password: string) => {
    const session = await api<{ user: User; csrf_token: string }>("/auth/login", {
      method: "POST",
      body: { email, password },
    });
    setCsrfToken(session.csrf_token);
    setUser(session.user);
  }, []);

  const register = useCallback(
    async (email: string, password: string, displayName: string, photo?: Blob | null) => {
      await api("/auth/register", { method: "POST", body: { email, password, display_name: displayName } });
      await login(email, password);
      if (photo) {
        // La photo est facultative : un échec ne doit jamais empêcher l'inscription (le menu proposera « Ajouter une photo »).
        try {
          setUser(await uploadAvatar(photo));
        } catch {
          // on garde le compte tel quel, sans photo
        }
      }
    },
    [login],
  );

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      setCsrfToken(null);
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, logout, setUser }),
    [user, loading, login, register, logout],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionState {
  const context = useContext(SessionContext);
  if (!context) throw new Error("useSession doit être utilisé dans <SessionProvider>");
  return context;
}
