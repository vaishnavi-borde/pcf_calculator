"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Leaf,
  Search,
  Plus,
  MessageSquare,
  Settings,
  LogOut,
  X,
  Moon,
  Sun,
  Pin,
  PinOff,
  MoreHorizontal,
  Trash2,
  EyeOff,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/lib/auth";
import { auth } from "@/lib/firebase";
import { usePreferences } from "@/lib/preferences";
import {
  loadPinnedRecords,
  togglePinnedRecord,
  removePinnedRecord,
  PinnedConversationRecord,
  PINNED_CONVERSATIONS_STORAGE_KEY,
} from "@/lib/pinnedConversations";
import { DeleteConversationDialog } from "./DeleteConversationDialog";

interface ConversationItem {
  id: string;
  title: string;
  updated_at?: string | null;
}

interface MenuState {
  conversation: ConversationItem;
  isPinned: boolean;
  top: number;
  left: number;
  openUpward: boolean;
  triggerEl: HTMLButtonElement | null;
}

const emptySubscribe = () => () => {};

export const Sidebar = ({
  isOpen,
  setIsOpen,
}: {
  isOpen: boolean;
  setIsOpen: (o: boolean) => void;
}) => {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useAuth();
  const { resolvedTheme, toggleTheme, showChatHistory, openSettings } = usePreferences();

  const mounted = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );

  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [pinnedRecords, setPinnedRecords] = useState<PinnedConversationRecord[]>(() =>
    loadPinnedRecords()
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [menuState, setMenuState] = useState<MenuState | null>(null);

  // Delete confirmation dialog state
  const [deleteTarget, setDeleteTarget] = useState<ConversationItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleStorage = (e: StorageEvent) => {
      if (e.key === PINNED_CONVERSATIONS_STORAGE_KEY) {
        setPinnedRecords(loadPinnedRecords());
      }
    };
    window.addEventListener("storage", handleStorage);
    return () => window.removeEventListener("storage", handleStorage);
  }, []);

  const loadedUserRef = useRef<string | null>(null);
  const loadedIdsRef = useRef<Set<string>>(new Set());

  // Load conversations from backend when authenticated (avoid refetching on every navigation between loaded chats)
  useEffect(() => {
    if (!user) {
      loadedUserRef.current = null;
      loadedIdsRef.current = new Set();
      return;
    }

    const activeChatId = pathname.startsWith("/chat/")
      ? pathname.slice(6).split("/")[0]
      : null;
    const hasLoadedForUser = loadedUserRef.current === user.uid;
    const isKnownChat = !activeChatId || loadedIdsRef.current.has(activeChatId);

    if (hasLoadedForUser && isKnownChat) {
      return;
    }

    let active = true;
    import("@/lib/api").then(({ apiClient }) => {
      apiClient
        .get("/v1/conversations/")
        .then((res) => {
          if (!active) return;
          const raw: ConversationItem[] = Array.isArray(res.data) ? res.data : [];
          const seen = new Set<string>();
          const deduped = raw.filter((item) => {
            if (!item?.id || seen.has(item.id)) return false;
            seen.add(item.id);
            return true;
          });
          loadedUserRef.current = user.uid;
          loadedIdsRef.current = seen;
          setConversations(deduped);
        })
        .catch((err) => {
          console.error("Failed to load conversations", err);
        });
    });
    return () => {
      active = false;
    };
  }, [user, pathname]);

  const visibleConversations = useMemo(
    () => (user ? conversations : []),
    [user, conversations]
  );

  // Close menu on outside click, Escape, or resize/scroll
  const closeMenu = useCallback((restoreFocus = false) => {
    setMenuState((prev) => {
      if (restoreFocus && prev?.triggerEl) {
        requestAnimationFrame(() => prev.triggerEl?.focus());
      }
      return null;
    });
  }, []);

  useEffect(() => {
    if (!menuState) return;

    const handlePointerDown = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node;
      if (menuRef.current && !menuRef.current.contains(target)) {
        if (menuState.triggerEl && menuState.triggerEl.contains(target)) {
          return;
        }
        closeMenu(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        closeMenu(true);
      }
    };

    const handleScrollOrResize = () => {
      closeMenu(false);
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("touchstart", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    window.addEventListener("resize", handleScrollOrResize);
    window.addEventListener("scroll", handleScrollOrResize, true);

    requestAnimationFrame(() => {
      const firstBtn = menuRef.current?.querySelector<HTMLButtonElement>('[role="menuitem"]');
      firstBtn?.focus();
    });

    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("touchstart", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("resize", handleScrollOrResize);
      window.removeEventListener("scroll", handleScrollOrResize, true);
    };
  }, [menuState, closeMenu]);

  const handleOpenMenu = (
    e: React.MouseEvent<HTMLButtonElement>,
    conv: ConversationItem,
    isPinned: boolean
  ) => {
    e.preventDefault();
    e.stopPropagation();

    if (menuState?.conversation.id === conv.id) {
      closeMenu(false);
      return;
    }

    const triggerEl = e.currentTarget;
    const rect = triggerEl.getBoundingClientRect();
    const menuWidth = 176;
    const estimatedHeight = 96;
    const spaceBelow = window.innerHeight - rect.bottom;
    const openUpward = spaceBelow < estimatedHeight + 16 && rect.top > spaceBelow;

    const top = openUpward ? rect.top - 6 : rect.bottom + 6;
    const rawLeft = rect.right - menuWidth + 8;
    const left = Math.max(8, Math.min(rawLeft, window.innerWidth - menuWidth - 8));

    setMenuState({
      conversation: conv,
      isPinned,
      top,
      left,
      openUpward,
      triggerEl,
    });
  };

  const handleTogglePin = (e: React.MouseEvent, convId: string) => {
    e.preventDefault();
    e.stopPropagation();
    setPinnedRecords((prev) => togglePinnedRecord(prev, convId));
    closeMenu(false);
  };

  const handleRequestDelete = (conv: ConversationItem) => {
    closeMenu(false);
    setDeleteError(null);
    setDeleteTarget(conv);
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || isDeleting) return;
    setIsDeleting(true);
    setDeleteError(null);

    try {
      const { apiClient } = await import("@/lib/api");
      await apiClient.delete(`/v1/conversations/${deleteTarget.id}`);

      // Server deletion succeeded: update sidebar & clean pinned metadata
      const deletedId = deleteTarget.id;
      setConversations((prev) => prev.filter((c) => c.id !== deletedId));
      setPinnedRecords((prev) => removePinnedRecord(prev, deletedId));
      setDeleteTarget(null);

      if (pathname === `/chat/${deletedId}`) {
        router.push("/");
      }
    } catch (err: unknown) {
      const axiosErr = err as {
        response?: { status?: number; data?: { detail?: string } };
        message?: string;
      };
      const status = axiosErr?.response?.status;
      if (status === 405 || status === 404 || status === 501) {
        setDeleteError(
          "The current backend API does not provide a delete conversation endpoint (DELETE /api/v1/conversations/{id}). Server-side deletion requires a separately authorized backend endpoint, so your conversation has been kept intact."
        );
      } else if (status === 401 || status === 403) {
        setDeleteError("You are not authorized to delete this conversation.");
      } else {
        setDeleteError(
          axiosErr?.response?.data?.detail ||
            axiosErr?.message ||
            "Network error while attempting to delete the conversation. Nothing was removed."
        );
      }
    } finally {
      setIsDeleting(false);
    }
  };

  const handleLogout = () => {
    auth?.signOut();
  };

  const handleMenuKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const items = Array.from(
      menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') || []
    );
    if (items.length === 0) return;

    const currentIndex = items.indexOf(document.activeElement as HTMLButtonElement);
    if (e.key === "ArrowDown") {
      e.preventDefault();
      items[(currentIndex + 1) % items.length]?.focus();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      items[(currentIndex - 1 + items.length) % items.length]?.focus();
    } else if (e.key === "Tab") {
      closeMenu(false);
    }
  };

  // Partition into Pinned & Recent without duplicates, respecting search query
  const { pinnedList, recentList } = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const filtered = query
      ? visibleConversations.filter((c) =>
          (c.title || "New Calculation").toLowerCase().includes(query)
        )
      : visibleConversations;

    const pinnedOrderMap = new Map<string, number>();
    pinnedRecords.forEach((rec, idx) => pinnedOrderMap.set(rec.id, idx));

    const pinned: ConversationItem[] = [];
    const recent: ConversationItem[] = [];

    for (const conv of filtered) {
      if (pinnedOrderMap.has(conv.id)) {
        pinned.push(conv);
      } else {
        recent.push(conv);
      }
    }

    pinned.sort((a, b) => (pinnedOrderMap.get(a.id) ?? 0) - (pinnedOrderMap.get(b.id) ?? 0));

    return { pinnedList: pinned, recentList: recent };
  }, [visibleConversations, pinnedRecords, searchQuery]);

  const renderConversationRow = (conv: ConversationItem, isPinned: boolean) => {
    const isActive = pathname === `/chat/${conv.id}`;
    const isMenuOpenForRow = menuState?.conversation.id === conv.id;
    const isHovered = hoveredId === conv.id;
    const showActions = isHovered || isMenuOpenForRow;
    const titleText = conv.title || "New Calculation";

    return (
      <div
        key={conv.id}
        onMouseEnter={() => setHoveredId(conv.id)}
        onMouseLeave={() => setHoveredId((prev) => (prev === conv.id ? null : prev))}
        className={cn(
          "group/row relative flex items-center rounded-lg transition-colors duration-150",
          isActive
            ? "bg-accent text-accent-foreground"
            : isMenuOpenForRow
            ? "bg-muted text-foreground"
            : "text-foreground hover:bg-muted/80"
        )}
      >
        <Link
          href={`/chat/${conv.id}`}
          onClick={() => setIsOpen(false)}
          className="flex-1 min-w-0 flex items-center gap-2.5 pl-3 pr-1.5 py-2 text-sm font-medium rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
        >
          {isPinned ? (
            <Pin
              aria-hidden="true"
              className={cn(
                "w-3.5 h-3.5 shrink-0 transition-colors",
                isActive ? "text-primary" : "text-primary/80"
              )}
            />
          ) : (
            <MessageSquare
              aria-hidden="true"
              className={cn(
                "w-4 h-4 shrink-0 transition-colors",
                isActive ? "text-primary" : "text-muted-foreground group-hover/row:text-foreground"
              )}
            />
          )}
          <span className="truncate">{titleText}</span>
        </Link>

        {/* Hover / Focus-Visible / Touch Actions */}
        <div
          className={cn(
            "flex items-center gap-0.5 pr-1.5 shrink-0 transition-opacity duration-150",
            showActions
              ? "opacity-100 pointer-events-auto"
              : "opacity-0 pointer-events-none has-[:focus-visible]:opacity-100 has-[:focus-visible]:pointer-events-auto [@media(hover:none)]:opacity-100 [@media(hover:none)]:pointer-events-auto"
          )}
        >
          <button
            type="button"
            onClick={(e) => handleTogglePin(e, conv.id)}
            aria-label={isPinned ? `Unpin ${titleText}` : `Pin ${titleText}`}
            title={isPinned ? "Unpin conversation" : "Pin conversation"}
            className={cn(
              "p-1.5 rounded-md transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40",
              isPinned
                ? "text-primary hover:bg-primary/15"
                : "text-muted-foreground hover:text-foreground hover:bg-background/70"
            )}
          >
            {isPinned ? <PinOff className="w-3.5 h-3.5" /> : <Pin className="w-3.5 h-3.5" />}
          </button>

          <button
            type="button"
            onClick={(e) => handleOpenMenu(e, conv, isPinned)}
            aria-label={`More options for ${titleText}`}
            aria-haspopup="menu"
            aria-expanded={isMenuOpenForRow}
            title="More options"
            className={cn(
              "p-1.5 rounded-md transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40",
              isMenuOpenForRow
                ? "bg-background text-foreground shadow-2xs"
                : "text-muted-foreground hover:text-foreground hover:bg-background/70"
            )}
          >
            <MoreHorizontal className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Mobile overlay */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 backdrop-blur-xs lg:hidden"
          onClick={() => setIsOpen(false)}
        />
      )}

      {/* Sidebar Panel */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] bg-glass backdrop-blur-xl border-r border-glass-border flex flex-col transition-transform duration-300 ease-in-out lg:translate-x-0 lg:static",
          isOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Header / Logo */}
        <div className="h-16 flex items-center px-5 gap-3 shrink-0">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-primary to-secondary flex items-center justify-center shrink-0 shadow-sm">
            <Leaf className="w-4 h-4 text-white" />
          </div>
          <span className="font-semibold text-lg tracking-tight text-foreground truncate">
            PCF Calculator
          </span>

          <button
            type="button"
            onClick={() => setIsOpen(false)}
            aria-label="Close sidebar"
            className="ml-auto lg:hidden p-2 text-muted-foreground hover:text-foreground hover:bg-muted rounded-full transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* New Calculation Action */}
        <div className="px-4 py-3 shrink-0">
          <Link
            href="/"
            onClick={() => setIsOpen(false)}
            className="flex items-center gap-2 w-full py-2.5 px-4 bg-primary text-primary-foreground font-medium rounded-xl hover:bg-primary/90 transition-colors shadow-sm shadow-primary/20"
          >
            <Plus className="w-5 h-5" />
            New Calculation
          </Link>
        </div>

        {/* Search */}
        {showChatHistory && (
          <div className="px-4 pb-2 shrink-0">
            <div className="relative group">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground group-focus-within:text-primary transition-colors pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search conversations..."
                aria-label="Search conversations"
                className="w-full bg-background/80 border border-border rounded-lg pl-9 pr-8 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  aria-label="Clear search"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 p-0.5 rounded text-muted-foreground hover:text-foreground cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
        )}

        {/* Navigation / Conversations */}
        <div className="flex-1 overflow-y-auto px-3 py-2 space-y-5">
          {!showChatHistory ? (
            <div className="mx-1 p-4 rounded-xl border border-dashed border-border bg-muted/30 text-center space-y-2">
              <EyeOff className="w-4 h-4 text-muted-foreground mx-auto" />
              <p className="text-xs font-medium text-foreground">Chat history hidden</p>
              <p className="text-[11px] text-muted-foreground leading-relaxed">
                Your saved calculations are still stored safely on the server.
              </p>
              <button
                type="button"
                onClick={() => {
                  setIsOpen(false);
                  openSettings();
                }}
                className="text-xs font-semibold text-primary hover:underline cursor-pointer"
              >
                Enable in Settings
              </button>
            </div>
          ) : (
            <>
              {/* Pinned Section */}
              {pinnedList.length > 0 && (
                <div>
                  <h3 className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider mb-1.5 px-2">
                    Pinned
                  </h3>
                  <nav aria-label="Pinned conversations" className="space-y-0.5">
                    {pinnedList.map((conv) => renderConversationRow(conv, true))}
                  </nav>
                </div>
              )}

              {/* Recent Section */}
              <div>
                <h3 className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider mb-1.5 px-2">
                  Recent
                </h3>
                {recentList.length > 0 ? (
                  <nav aria-label="Recent conversations" className="space-y-0.5">
                    {recentList.map((conv) => renderConversationRow(conv, false))}
                  </nav>
                ) : (
                  <p className="px-2 py-2 text-xs text-muted-foreground">
                    {searchQuery
                      ? "No conversations match your search."
                      : pinnedList.length > 0
                      ? "All conversations are pinned above."
                      : "No conversations yet."}
                  </p>
                )}
              </div>
            </>
          )}
        </div>

        {/* User Profile & Settings Footer */}
        <div className="p-4 shrink-0 border-t border-border/60 space-y-2">
          <div className="flex items-center justify-between px-1 text-muted-foreground">
            <button
              type="button"
              onClick={() => {
                setIsOpen(false);
                openSettings();
              }}
              aria-label="Open settings"
              className="px-2.5 py-2 hover:bg-muted hover:text-foreground rounded-lg transition-colors flex items-center gap-2 text-sm font-medium cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
            >
              <Settings className="w-4 h-4" />
              <span>Settings</span>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              title={resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              className="p-2 hover:bg-muted hover:text-foreground rounded-lg transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
            >
              {mounted && resolvedTheme === "dark" ? (
                <Sun className="w-4 h-4" />
              ) : (
                <Moon className="w-4 h-4" />
              )}
            </button>
          </div>

          <div className="flex items-center gap-3 px-2 py-2">
            <div className="w-8 h-8 rounded-full bg-accent text-accent-foreground border border-border flex items-center justify-center text-sm font-semibold shrink-0">
              {user?.email?.charAt(0).toUpperCase() || "U"}
            </div>
            <div className="flex-1 min-w-0 flex flex-col">
              <span className="text-sm font-medium text-foreground truncate">
                {user?.email?.split("@")[0] || "User"}
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign out"
              title="Sign Out"
              className="p-2 text-muted-foreground hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-500/10 rounded-lg transition-colors shrink-0 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/40"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Portal Three-Dot Menu (unclipped regardless of sidebar scroll/overflow) */}
      {mounted &&
        menuState &&
        createPortal(
          <div
            ref={menuRef}
            role="menu"
            aria-label={`Actions for ${menuState.conversation.title || "New Calculation"}`}
            onKeyDown={handleMenuKeyDown}
            style={{
              top: menuState.top,
              left: menuState.left,
              transform: menuState.openUpward ? "translateY(-100%)" : undefined,
            }}
            className="fixed z-[70] w-44 rounded-xl border border-border bg-card text-card-foreground shadow-xl p-1 animate-in fade-in duration-100"
          >
            <button
              type="button"
              role="menuitem"
              onClick={(e) => handleTogglePin(e, menuState.conversation.id)}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium text-foreground hover:bg-muted transition-colors cursor-pointer text-left focus:outline-none focus:bg-muted"
            >
              {menuState.isPinned ? (
                <>
                  <PinOff className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
                  <span>Unpin</span>
                </>
              ) : (
                <>
                  <Pin className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
                  <span>Pin</span>
                </>
              )}
            </button>

            <button
              type="button"
              role="menuitem"
              onClick={() => handleRequestDelete(menuState.conversation)}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 transition-colors cursor-pointer text-left focus:outline-none focus:bg-rose-500/10"
            >
              <Trash2 className="w-3.5 h-3.5 shrink-0" />
              <span>Delete</span>
            </button>
          </div>,
          document.body
        )}

      {/* Delete Confirmation Modal */}
      <DeleteConversationDialog
        conversation={deleteTarget}
        isDeleting={isDeleting}
        errorMessage={deleteError}
        onCancel={() => {
          if (!isDeleting) {
            setDeleteTarget(null);
            setDeleteError(null);
          }
        }}
        onConfirm={handleConfirmDelete}
      />
    </>
  );
};
