"use client";

import React, { createContext, useContext, useEffect, useState, useCallback, useSyncExternalStore } from "react";

export type ThemeMode = "dark" | "light" | "system";
export type ResolvedTheme = "dark" | "light";

const THEME_STORAGE_KEY = "pcf_theme";
const SHOW_HISTORY_STORAGE_KEY = "pcf_pref_show_history";
const SHOW_CONTEXT_PANEL_STORAGE_KEY = "pcf_pref_show_context_panel";
const PREFS_EVENT = "pcf-preferences-changed";

interface PreferencesContextType {
  theme: ThemeMode;
  resolvedTheme: ResolvedTheme;
  setTheme: (theme: ThemeMode) => void;
  toggleTheme: () => void;
  showChatHistory: boolean;
  setShowChatHistory: (show: boolean) => void;
  showContextPanel: boolean;
  setShowContextPanel: (show: boolean) => void;
  isSettingsOpen: boolean;
  openSettings: () => void;
  closeSettings: () => void;
}

const PreferencesContext = createContext<PreferencesContextType>({
  theme: "system",
  resolvedTheme: "light",
  setTheme: () => {},
  toggleTheme: () => {},
  showChatHistory: true,
  setShowChatHistory: () => {},
  showContextPanel: true,
  setShowContextPanel: () => {},
  isSettingsOpen: false,
  openSettings: () => {},
  closeSettings: () => {},
});

function isValidThemeMode(val: string | null): val is ThemeMode {
  return val === "dark" || val === "light" || val === "system";
}

function getSystemTheme(): ResolvedTheme {
  if (typeof window === "undefined") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function readThemeSnapshot(): ThemeMode {
  if (typeof window === "undefined") return "system";
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isValidThemeMode(stored) ? stored : "system";
  } catch {
    return "system";
  }
}

function readResolvedThemeSnapshot(): ResolvedTheme {
  const mode = readThemeSnapshot();
  return mode === "system" ? getSystemTheme() : mode;
}

function readBooleanSnapshot(key: string, fallback: boolean): boolean {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    if (raw === "true") return true;
    if (raw === "false") return false;
    return fallback;
  } catch {
    return fallback;
  }
}

function applyThemeToDocument(mode: ThemeMode): ResolvedTheme {
  const resolved: ResolvedTheme = mode === "system" ? getSystemTheme() : mode;
  if (typeof document !== "undefined") {
    const root = document.documentElement;
    if (resolved === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    root.style.colorScheme = resolved;
    root.dataset.theme = resolved;
  }
  return resolved;
}

function subscribePreferences(onStoreChange: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");

  const handleChange = () => onStoreChange();
  mediaQuery.addEventListener("change", handleChange);
  window.addEventListener("storage", handleChange);
  window.addEventListener(PREFS_EVENT, handleChange);

  return () => {
    mediaQuery.removeEventListener("change", handleChange);
    window.removeEventListener("storage", handleChange);
    window.removeEventListener(PREFS_EVENT, handleChange);
  };
}

export const PreferencesProvider = ({ children }: { children: React.ReactNode }) => {
  const theme = useSyncExternalStore<ThemeMode>(
    subscribePreferences,
    readThemeSnapshot,
    () => "system"
  );

  const resolvedTheme = useSyncExternalStore<ResolvedTheme>(
    subscribePreferences,
    readResolvedThemeSnapshot,
    () => "light"
  );

  const showChatHistory = useSyncExternalStore<boolean>(
    subscribePreferences,
    () => readBooleanSnapshot(SHOW_HISTORY_STORAGE_KEY, true),
    () => true
  );

  const showContextPanel = useSyncExternalStore<boolean>(
    subscribePreferences,
    () => readBooleanSnapshot(SHOW_CONTEXT_PANEL_STORAGE_KEY, true),
    () => true
  );

  const [isSettingsOpen, setIsSettingsOpen] = useState<boolean>(false);

  // Sync DOM <html> class and color-scheme whenever theme or system preference changes
  useEffect(() => {
    applyThemeToDocument(theme);
  }, [theme, resolvedTheme]);

  const setTheme = useCallback((nextTheme: ThemeMode) => {
    applyThemeToDocument(nextTheme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
    } catch {
      // Ignore storage write errors
    }
    window.dispatchEvent(new Event(PREFS_EVENT));
  }, []);

  const toggleTheme = useCallback(() => {
    const nextTheme: ThemeMode = resolvedTheme === "dark" ? "light" : "dark";
    setTheme(nextTheme);
  }, [resolvedTheme, setTheme]);

  const setShowChatHistory = useCallback((show: boolean) => {
    try {
      window.localStorage.setItem(SHOW_HISTORY_STORAGE_KEY, String(show));
    } catch {
      // Ignore storage write errors
    }
    window.dispatchEvent(new Event(PREFS_EVENT));
  }, []);

  const setShowContextPanel = useCallback((show: boolean) => {
    try {
      window.localStorage.setItem(SHOW_CONTEXT_PANEL_STORAGE_KEY, String(show));
    } catch {
      // Ignore storage write errors
    }
    window.dispatchEvent(new Event(PREFS_EVENT));
  }, []);

  const openSettings = useCallback(() => setIsSettingsOpen(true), []);
  const closeSettings = useCallback(() => setIsSettingsOpen(false), []);

  return (
    <PreferencesContext.Provider
      value={{
        theme,
        resolvedTheme,
        setTheme,
        toggleTheme,
        showChatHistory,
        setShowChatHistory,
        showContextPanel,
        setShowContextPanel,
        isSettingsOpen,
        openSettings,
        closeSettings,
      }}
    >
      {children}
    </PreferencesContext.Provider>
  );
};

export const usePreferences = () => useContext(PreferencesContext);

/**
 * Inline pre-hydration script to apply saved theme immediately before first paint
 * and prevent visible light/dark flash on initial page load.
 */
export const THEME_INIT_SCRIPT = `
(function() {
  try {
    var stored = window.localStorage.getItem('${THEME_STORAGE_KEY}');
    var mode = (stored === 'dark' || stored === 'light' || stored === 'system') ? stored : 'system';
    var isDark = mode === 'dark' || (mode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    var root = document.documentElement;
    if (isDark) {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    root.style.colorScheme = isDark ? 'dark' : 'light';
    root.dataset.theme = isDark ? 'dark' : 'light';
  } catch (e) {}
})();
`;
