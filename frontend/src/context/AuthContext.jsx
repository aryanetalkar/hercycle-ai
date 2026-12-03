import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  fetchMeRequest,
  loginRequest,
  logoutRequest,
  registerRequest,
} from "../api/auth";
import { TOKEN_STORAGE_KEY } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() =>
    sessionStorage.getItem(TOKEN_STORAGE_KEY)
  );
  const [isLoading, setIsLoading] = useState(() =>
    Boolean(sessionStorage.getItem(TOKEN_STORAGE_KEY))
  );

  const clearSession = useCallback(() => {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;

    async function hydrateUser() {
      if (!token) {
        setIsLoading(false);
        return;
      }
      try {
        const data = await fetchMeRequest();
        if (active) {
          setUser(data.user);
        }
      } catch {
        if (active) {
          clearSession();
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    hydrateUser();
    return () => {
      active = false;
    };
  }, [token, clearSession]);

  useEffect(() => {
    function handleUnauthorized() {
      clearSession();
    }
    window.addEventListener("hercycle:unauthorized", handleUnauthorized);
    return () =>
      window.removeEventListener("hercycle:unauthorized", handleUnauthorized);
  }, [clearSession]);

  const register = useCallback(async (payload) => {
    const data = await registerRequest(payload);
    sessionStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const login = useCallback(async (payload) => {
    const data = await loginRequest(payload);
    sessionStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (sessionStorage.getItem(TOKEN_STORAGE_KEY)) {
        await logoutRequest();
      }
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const value = {
    user,
    token,
    isAuthenticated: Boolean(user && token),
    isLoading,
    register,
    login,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
