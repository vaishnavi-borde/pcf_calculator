export interface PinnedConversationRecord {
  id: string;
  pinnedAt: number;
}

export const PINNED_CONVERSATIONS_STORAGE_KEY = "pcf_pinned_conversations_v1";

/**
 * Safely loads pinned conversation IDs and metadata from localStorage.
 * Stores only IDs and timestamps (never conversation messages or user secrets).
 * Handles missing, malformed, or outdated storage formats gracefully.
 */
export function loadPinnedRecords(): PinnedConversationRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(PINNED_CONVERSATIONS_STORAGE_KEY);
    if (!raw) return [];

    const parsed = JSON.parse(raw);
    const list: unknown[] = Array.isArray(parsed)
      ? parsed
      : parsed && typeof parsed === "object" && Array.isArray((parsed as { items?: unknown[] }).items)
      ? (parsed as { items: unknown[] }).items
      : [];

    const seen = new Set<string>();
    const sanitized: PinnedConversationRecord[] = [];

    for (const item of list) {
      if (typeof item === "string" && item.trim()) {
        if (!seen.has(item)) {
          seen.add(item);
          sanitized.push({ id: item, pinnedAt: 0 });
        }
      } else if (item && typeof item === "object") {
        const record = item as { id?: unknown; pinnedAt?: unknown };
        if (typeof record.id === "string" && record.id.trim() && !seen.has(record.id)) {
          seen.add(record.id);
          const pinnedAt =
            typeof record.pinnedAt === "number" && Number.isFinite(record.pinnedAt)
              ? record.pinnedAt
              : 0;
          sanitized.push({ id: record.id, pinnedAt });
        }
      }
    }

    return sanitized;
  } catch {
    return [];
  }
}

/**
 * Persists sanitized pinned conversation metadata to localStorage.
 */
export function savePinnedRecords(records: PinnedConversationRecord[]): void {
  if (typeof window === "undefined") return;
  try {
    const seen = new Set<string>();
    const clean = records.filter((r) => {
      if (!r || typeof r.id !== "string" || !r.id.trim() || seen.has(r.id)) return false;
      seen.add(r.id);
      return true;
    });

    window.localStorage.setItem(
      PINNED_CONVERSATIONS_STORAGE_KEY,
      JSON.stringify({ version: 1, items: clean })
    );
  } catch {
    // Ignore storage quota / privacy mode errors
  }
}

export function togglePinnedRecord(
  records: PinnedConversationRecord[],
  conversationId: string
): PinnedConversationRecord[] {
  const exists = records.some((r) => r.id === conversationId);
  const next = exists
    ? records.filter((r) => r.id !== conversationId)
    : [{ id: conversationId, pinnedAt: Date.now() }, ...records];
  savePinnedRecords(next);
  return next;
}

export function removePinnedRecord(
  records: PinnedConversationRecord[],
  conversationId: string
): PinnedConversationRecord[] {
  if (!records.some((r) => r.id === conversationId)) return records;
  const next = records.filter((r) => r.id !== conversationId);
  savePinnedRecords(next);
  return next;
}
