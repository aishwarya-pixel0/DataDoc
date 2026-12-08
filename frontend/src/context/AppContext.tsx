import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { datasetApi, extractErrorMessage, preprocessingApi } from "@/services/api";
import type { SessionInfo, ToastMessage } from "@/types";

interface AppContextValue {
  theme: "light" | "dark";
  toggleTheme: () => void;
  session: SessionInfo | null;
  setSession: (s: SessionInfo | null) => void;
  refreshSession: () => Promise<void>;
  clearSession: () => Promise<void>;
  undo: () => Promise<void>;
  redo: () => Promise<void>;
  toasts: ToastMessage[];
  addToast: (toast: Omit<ToastMessage, "id">) => void;
  removeToast: (id: string) => void;
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (v: boolean) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

const SESSION_STORAGE_KEY = "datadoctor_session_id";
const THEME_STORAGE_KEY = "datadoctor_theme";

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    return saved === "dark" ? "dark" : "light";
  });
  const [session, setSessionState] = useState<SessionInfo | null>(null);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (toast: Omit<ToastMessage, "id">) => {
      const id = `toast_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { ...toast, id }]);
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4500);
    },
    []
  );

  const setSession = useCallback((s: SessionInfo | null) => {
    setSessionState(s);
    if (s) {
      localStorage.setItem(SESSION_STORAGE_KEY, s.session_id);
    } else {
      localStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    const sid = session?.session_id || localStorage.getItem(SESSION_STORAGE_KEY);
    if (!sid) return;
    try {
      const info = await datasetApi.getInfo(sid);
      setSession(info);
    } catch {
      setSession(null);
    }
  }, [session?.session_id, setSession]);

  useEffect(() => {
    const savedSid = localStorage.getItem(SESSION_STORAGE_KEY);
    if (savedSid) {
      datasetApi
        .getInfo(savedSid)
        .then((info) => setSessionState(info))
        .catch(() => localStorage.removeItem(SESSION_STORAGE_KEY));
    }
  }, []);

  const clearSession = useCallback(async () => {
    if (session?.session_id) {
      try {
        await datasetApi.deleteSession(session.session_id);
      } catch {
        // Ignore if already expired
      }
    }
    setSession(null);
    addToast({ title: "Session cleared", variant: "info" });
  }, [session?.session_id, setSession, addToast]);

  const undo = useCallback(async () => {
    if (!session) return;
    try {
      const res = await preprocessingApi.undo(session.session_id);
      setSession(res.session);
      addToast({ title: "Undid last transformation", variant: "info" });
    } catch (err) {
      addToast({ title: "Undo failed", description: extractErrorMessage(err), variant: "error" });
    }
  }, [session, setSession, addToast]);

  const redo = useCallback(async () => {
    if (!session) return;
    try {
      const res = await preprocessingApi.redo(session.session_id);
      setSession(res.session);
      addToast({ title: "Redid transformation", variant: "info" });
    } catch (err) {
      addToast({ title: "Redo failed", description: extractErrorMessage(err), variant: "error" });
    }
  }, [session, setSession, addToast]);

  return (
    <AppContext.Provider
      value={{
        theme,
        toggleTheme,
        session,
        setSession,
        refreshSession,
        clearSession,
        undo,
        redo,
        toasts,
        addToast,
        removeToast,
        sidebarCollapsed,
        setSidebarCollapsed,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
