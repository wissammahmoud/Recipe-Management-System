import { create } from "zustand";
import type { WSEvent } from "@/types";

interface WSState {
  connected: boolean;
  sharedCount: number;
  lastEvent: WSEvent | null;
  setConnected: (connected: boolean) => void;
  incrementSharedCount: () => void;
  resetSharedCount: () => void;
  setLastEvent: (event: WSEvent) => void;
}

export const useWSStore = create<WSState>((set) => ({
  connected: false,
  sharedCount: 0,
  lastEvent: null,
  setConnected: (connected) => set({ connected }),
  incrementSharedCount: () => set((s) => ({ sharedCount: s.sharedCount + 1 })),
  resetSharedCount: () => set({ sharedCount: 0 }),
  setLastEvent: (event) => set({ lastEvent: event }),
}));
