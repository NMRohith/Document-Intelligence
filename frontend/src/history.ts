// Keeps the conversation in the browser (localStorage), so it survives a page refresh.
// Each user has their own. It stays on this computer and is never sent to the backend.

import type { ChatResponse } from "./types";

export interface Exchange {
  id: number;
  question: string;
  response: ChatResponse;
}

const MAX_EXCHANGES = 50; // older ones are dropped, because browsers limit the space

function storageKey(userId: string): string {
  return `knowledge-vault-chat-${userId}`;
}

export function loadHistory(userId: string): Exchange[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(storageKey(userId)) ?? "[]");
    return Array.isArray(saved) ? (saved as Exchange[]) : [];
  } catch {
    return []; // unreadable data: start with an empty conversation
  }
}

/** Save the conversation and return it, cut down to the newest exchanges. */
export function saveHistory(userId: string, exchanges: Exchange[]): Exchange[] {
  const newest = exchanges.slice(-MAX_EXCHANGES);
  try {
    localStorage.setItem(storageKey(userId), JSON.stringify(newest));
  } catch {
    // Storage is full or blocked. The chat still works; it just won't survive a refresh.
  }
  return newest;
}

export function clearHistory(userId: string): void {
  localStorage.removeItem(storageKey(userId));
}
