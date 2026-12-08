"use client";

import React, { useEffect, useState } from "react";
import {
  X,
  Palette,
  MessageSquare,
  Info,
  User as UserIcon,
  Sun,
  Moon,
  Monitor,
  Check,
  LogOut,
  Shield,
  Leaf,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { usePreferences, ThemeMode } from "@/lib/preferences";
import { useAuth } from "@/lib/auth";
import { auth } from "@/lib/firebase";

type SettingsSectionId = "appearance" | "chat" | "about" | "account";

const SECTIONS: { id: SettingsSectionId; label: string; icon: React.ElementType }[] = [
  { id: "appearance", label: "Appearance", icon: Palette },
  { id: "chat", label: "Chat Preferences", icon: MessageSquare },
  { id: "about", label: "Application", icon: Info },
  { id: "account", label: "Account", icon: UserIcon },
];

const THEME_OPTIONS: {
  value: ThemeMode;
  label: string;
  description: string;
  icon: React.ElementType;
}[] = [
  {
    value: "light",
    label: "Light",
    description: "Warm neutral surface with crisp charcoal typography",
    icon: Sun,
  },
  {
    value: "dark",
    label: "Dark",
    description: "Deep forest-slate palette tuned for low-light focus",
    icon: Moon,
  },
  {
    value: "system",
    label: "System",
    description: "Automatically follow your operating system setting",
    icon: Monitor,
  },
];

export const SettingsModal: React.FC = () => {
  const {
    isSettingsOpen,
    closeSettings,
    theme,
    resolvedTheme,
    setTheme,
    showChatHistory,
    setShowChatHistory,
    showContextPanel,
    setShowContextPanel,
  } = usePreferences();

  const { user, isAdmin } = useAuth();
  const [activeSection, setActiveSection] = useState<SettingsSectionId>("appearance");
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    if (!isSettingsOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        closeSettings();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isSettingsOpen, closeSettings]);

  if (!isSettingsOpen) return null;

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await auth?.signOut();
      closeSettings();
    } catch (err) {
      console.error("Sign out error:", err);
    } finally {
      setSigningOut(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[75] flex items-center justify-center p-3 sm:p-6 bg-black/50 backdrop-blur-xs animate-in fade-in duration-150"
      role="presentation"
      onClick={closeSettings}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-modal-title"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-2xl max-h-[90dvh] flex flex-col rounded-2xl border border-border bg-card text-card-foreground shadow-2xl overflow-hidden animate-in zoom-in-95 duration-150"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-border shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-primary/15 text-primary flex items-center justify-center">
              <Leaf className="w-4 h-4" />
            </div>
            <div>
              <h2 id="settings-modal-title" className="text-base font-semibold text-foreground">
                Settings
              </h2>
              <p className="text-xs text-muted-foreground">
                Customize appearance, workspace behavior, and account details
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={closeSettings}
            aria-label="Close settings"
            className="p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted transition-colors cursor-pointer focus:outline-none focus:ring-2 focus:ring-primary/30"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body: Section Navigation + Content */}
        <div className="flex flex-col sm:flex-row flex-1 min-h-0 overflow-hidden">
          {/* Section Nav */}
          <nav
            aria-label="Settings sections"
            className="sm:w-48 shrink-0 border-b sm:border-b-0 sm:border-r border-border bg-muted/30 p-2.5 flex sm:flex-col gap-1 overflow-x-auto"
          >
            {SECTIONS.map((sec) => {
              const Icon = sec.icon;
              const isSelected = activeSection === sec.id;
              return (
                <button
                  key={sec.id}
                  type="button"
                  onClick={() => setActiveSection(sec.id)}
                  aria-current={isSelected ? "page" : undefined}
                  className={cn(
                    "flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition-colors whitespace-nowrap cursor-pointer text-left focus:outline-none focus:ring-2 focus:ring-primary/30",
                    isSelected
                      ? "bg-accent text-accent-foreground font-semibold shadow-2xs"
                      : "text-muted-foreground hover:text-foreground hover:bg-muted/70"
                  )}
                >
                  <Icon className={cn("w-4 h-4 shrink-0", isSelected && "text-primary")} />
                  <span>{sec.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Section Content */}
          <div className="flex-1 overflow-y-auto p-5 space-y-5">
            {activeSection === "appearance" && (
              <section aria-labelledby="settings-appearance-heading" className="space-y-4">
                <div>
                  <h3 id="settings-appearance-heading" className="text-sm font-semibold text-foreground">
                    Appearance
                  </h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Choose how PCF Calculator looks across all workspaces, panels, and dialogs. Active theme:{" "}
                    <span className="font-semibold text-foreground capitalize">
                      {theme === "system" ? `System (${resolvedTheme})` : theme}
                    </span>.
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-2.5" role="radiogroup" aria-label="Theme selection">
                  {THEME_OPTIONS.map((opt) => {
                    const Icon = opt.icon;
                    const isSelected = theme === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        role="radio"
                        aria-checked={isSelected}
                        onClick={() => setTheme(opt.value)}
                        className={cn(
                          "w-full p-3.5 rounded-xl border text-left transition-all flex items-center justify-between gap-3 cursor-pointer focus:outline-none focus:ring-2 focus:ring-primary/30",
                          isSelected
                            ? "border-primary bg-primary/10 ring-1 ring-primary/30"
                            : "border-border bg-background hover:bg-muted/50 hover:border-primary/40"
                        )}
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <div
                            className={cn(
                              "w-9 h-9 rounded-lg flex items-center justify-center shrink-0 border",
                              isSelected
                                ? "bg-primary text-primary-foreground border-primary"
                                : "bg-muted text-muted-foreground border-border"
                            )}
                          >
                            <Icon className="w-4 h-4" />
                          </div>
                          <div className="min-w-0">
                            <div className="text-sm font-semibold text-foreground flex items-center gap-2">
                              <span>{opt.label}</span>
                              {opt.value === "system" && theme === "system" && (
                                <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-muted text-muted-foreground capitalize">
                                  {resolvedTheme}
                                </span>
                              )}
                            </div>
                            <p className="text-xs text-muted-foreground mt-0.5 truncate sm:whitespace-normal">
                              {opt.description}
                            </p>
                          </div>
                        </div>

                        <div
                          className={cn(
                            "w-5 h-5 rounded-full flex items-center justify-center shrink-0 border transition-colors",
                            isSelected
                              ? "bg-primary border-primary text-primary-foreground"
                              : "border-border bg-background"
                          )}
                        >
                          {isSelected && <Check className="w-3 h-3" />}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </section>
            )}

            {activeSection === "chat" && (
              <section aria-labelledby="settings-chat-heading" className="space-y-4">
                <div>
                  <h3 id="settings-chat-heading" className="text-sm font-semibold text-foreground">
                    Chat Preferences
                  </h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Configure sidebar history visibility and workspace layout behavior.
                  </p>
                </div>

                <div className="space-y-3">
                  {/* Show Chat History Toggle */}
                  <div className="p-4 rounded-xl border border-border bg-background flex items-center justify-between gap-4">
                    <div className="space-y-0.5">
                      <label
                        htmlFor="toggle-chat-history"
                        className="text-sm font-medium text-foreground cursor-pointer"
                      >
                        Display chat history in sidebar
                      </label>
                      <p className="text-xs text-muted-foreground leading-relaxed">
                        Show your Pinned and Recent calculations in the navigation sidebar. Disabling hides the list without deleting server records.
                      </p>
                    </div>

                    <button
                      id="toggle-chat-history"
                      type="button"
                      role="switch"
                      aria-checked={showChatHistory}
                      aria-label="Display chat history in sidebar"
                      onClick={() => setShowChatHistory(!showChatHistory)}
                      className={cn(
                        "relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-primary/40",
                        showChatHistory ? "bg-primary" : "bg-muted-foreground/30"
                      )}
                    >
                      <span
                        className={cn(
                          "pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-200",
                          showChatHistory ? "translate-x-5" : "translate-x-0"
                        )}
                      />
                    </button>
                  </div>

                  {/* Show Context Panel Toggle */}
                  <div className="p-4 rounded-xl border border-border bg-background flex items-center justify-between gap-4">
                    <div className="space-y-0.5">
                      <label
                        htmlFor="toggle-context-panel"
                        className="text-sm font-medium text-foreground cursor-pointer"
                      >
                        Show Context Details inspector
                      </label>
                      <p className="text-xs text-muted-foreground leading-relaxed">
                        Display the right-hand Product, Lifecycle, and Data summary panel on wide desktop screens.
                      </p>
                    </div>

                    <button
                      id="toggle-context-panel"
                      type="button"
                      role="switch"
                      aria-checked={showContextPanel}
                      aria-label="Show Context Details inspector"
                      onClick={() => setShowContextPanel(!showContextPanel)}
                      className={cn(
                        "relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-primary/40",
                        showContextPanel ? "bg-primary" : "bg-muted-foreground/30"
                      )}
                    >
                      <span
                        className={cn(
                          "pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-200",
                          showContextPanel ? "translate-x-5" : "translate-x-0"
                        )}
                      />
                    </button>
                  </div>
                </div>
              </section>
            )}

            {activeSection === "about" && (
              <section aria-labelledby="settings-about-heading" className="space-y-4">
                <div>
                  <h3 id="settings-about-heading" className="text-sm font-semibold text-foreground">
                    Application Information
                  </h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Platform details and carbon-accounting methodology standards.
                  </p>
                </div>

                <div className="p-4 rounded-xl border border-border bg-background space-y-3 text-xs">
                  <div className="flex items-center justify-between py-1 border-b border-border/60">
                    <span className="text-muted-foreground">Product Name</span>
                    <span className="font-semibold text-foreground">PCF Calculator</span>
                  </div>
                  <div className="flex items-center justify-between py-1 border-b border-border/60">
                    <span className="text-muted-foreground">Version</span>
                    <span className="font-mono font-semibold text-foreground">v0.1.0</span>
                  </div>
                  <div className="flex items-center justify-between py-1 border-b border-border/60">
                    <span className="text-muted-foreground">Standards Scope</span>
                    <span className="font-medium text-foreground">ISO 14067 &amp; GHG Protocol</span>
                  </div>
                  <div className="pt-1 space-y-1">
                    <span className="text-muted-foreground block">Description</span>
                    <p className="text-foreground/90 leading-relaxed">
                      Enterprise Product Carbon Footprint intelligence workspace for conversational lifecycle modeling, verified benchmark emission factor matching, and deterministic CO2e accounting.
                    </p>
                  </div>
                </div>
              </section>
            )}

            {activeSection === "account" && (
              <section aria-labelledby="settings-account-heading" className="space-y-4">
                <div>
                  <h3 id="settings-account-heading" className="text-sm font-semibold text-foreground">
                    Account
                  </h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Active session profile managed via Firebase Authentication.
                  </p>
                </div>

                {user ? (
                  <div className="p-4 rounded-xl border border-border bg-background space-y-4">
                    <div className="flex items-center gap-3">
                      <div className="w-11 h-11 rounded-full bg-accent text-accent-foreground border border-border flex items-center justify-center text-base font-bold shrink-0">
                        {user.email?.charAt(0).toUpperCase() || "U"}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-semibold text-foreground truncate">
                          {user.displayName || user.email?.split("@")[0] || "Authenticated User"}
                        </div>
                        <div className="text-xs text-muted-foreground truncate">
                          {user.email || "No email provided"}
                        </div>
                      </div>
                      {isAdmin && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-primary/15 text-primary text-[11px] font-semibold border border-primary/25 shrink-0">
                          <Shield className="w-3 h-3" />
                          Admin
                        </span>
                      )}
                    </div>

                    <div className="text-xs pt-3 border-t border-border/60 flex items-center justify-between text-muted-foreground">
                      <span>Account ID</span>
                      <span className="font-mono text-foreground">{user.uid.slice(0, 12)}&hellip;</span>
                    </div>

                    <div className="pt-2 flex justify-end">
                      <button
                        type="button"
                        onClick={handleLogout}
                        disabled={signingOut}
                        className="px-4 py-2 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300 hover:bg-rose-500/20 text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-rose-500/30"
                      >
                        <LogOut className="w-3.5 h-3.5" />
                        <span>{signingOut ? "Signing out..." : "Sign Out"}</span>
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="p-4 rounded-xl border border-border bg-background text-xs text-muted-foreground">
                    Not currently signed in.
                  </div>
                )}
              </section>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-border bg-muted/20 flex justify-end shrink-0">
          <button
            type="button"
            onClick={closeSettings}
            className="px-4 py-2 rounded-xl bg-primary text-primary-foreground hover:bg-primary/90 text-xs font-semibold transition-colors cursor-pointer focus:outline-none focus:ring-2 focus:ring-primary/30"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
