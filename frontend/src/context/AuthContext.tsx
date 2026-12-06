import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";
import type { User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  canOperate: boolean;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("geosentinel_token");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => {
        localStorage.removeItem("geosentinel_token");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (username: string, password: string) => {
    const res = await api.login(username, password);
    localStorage.setItem("geosentinel_token", res.access_token);
    setUser(res.user);
  };

  const logout = () => {
    localStorage.removeItem("geosentinel_token");
    setUser(null);
  };

  const canOperate = Boolean(user && (user.role === "admin" || user.role === "analyst"));
  const isAdmin = Boolean(user && user.role === "admin");

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, canOperate, isAdmin }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
