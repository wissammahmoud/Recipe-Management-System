import { useEffect, useRef, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { config } from "@/api/config";
import { useAuthStore } from "@/store/authStore";
import { useWSStore } from "@/store/websocketStore";
import type { WSEvent } from "@/types";

const RECONNECT_BASE_MS = 1000;
const RECONNECT_MAX_MS = 30000;

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttempt = useRef(0);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>();

  const { accessToken, isAuthenticated } = useAuthStore();
  const { setConnected, incrementSharedCount, setLastEvent } = useWSStore();
  const queryClient = useQueryClient();

  const handleEvent = useCallback(
    (event: WSEvent) => {
      setLastEvent(event);

      switch (event.event) {
        case "recipe_shared":
          incrementSharedCount();
          toast.success("A recipe was shared with you!");
          queryClient.invalidateQueries({ queryKey: ["shared-with-me"] });
          break;

        case "recipe_updated":
          queryClient.invalidateQueries({
            queryKey: ["recipe", event.payload.recipe_id],
          });
          queryClient.invalidateQueries({ queryKey: ["recipes"] });
          break;

        case "recipe_deleted":
          queryClient.invalidateQueries({ queryKey: ["recipes"] });
          queryClient.invalidateQueries({ queryKey: ["shared-with-me"] });
          break;

        case "share_revoked":
          queryClient.invalidateQueries({ queryKey: ["shared-with-me"] });
          toast("A shared recipe was revoked", { icon: "🔒" });
          break;

        case "ai_job_progress":
        case "ai_job_complete":
          // Will be handled by AI feature components in Phase 4
          break;

        case "connection_ack":
          break;

        default:
          break;
      }
    },
    [incrementSharedCount, setLastEvent, queryClient]
  );

  const connect = useCallback(() => {
    if (!accessToken || !isAuthenticated) return;
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const wsUrl = `${config.wsBaseUrl}/ws?token=${accessToken}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      reconnectAttempt.current = 0;
    };

    ws.onmessage = (e) => {
      try {
        const event: WSEvent = JSON.parse(e.data);
        handleEvent(event);
      } catch {
        // ignore malformed messages
      }
    };

    ws.onclose = (e) => {
      setConnected(false);
      wsRef.current = null;

      // Auto-reconnect with exponential backoff + jitter
      if (e.code !== 4001 && isAuthenticated) {
        const delay = Math.min(
          RECONNECT_BASE_MS * Math.pow(2, reconnectAttempt.current) +
            Math.random() * 1000,
          RECONNECT_MAX_MS
        );
        reconnectAttempt.current++;
        reconnectTimer.current = setTimeout(connect, delay);
      }
    };

    ws.onerror = () => {
      // onclose will handle reconnect
    };
  }, [accessToken, isAuthenticated, setConnected, handleEvent]);

  useEffect(() => {
    connect();

    return () => {
      clearTimeout(reconnectTimer.current);
      if (wsRef.current) {
        wsRef.current.close(1000);
        wsRef.current = null;
      }
    };
  }, [connect]);

  const sendMessage = useCallback((event: string, payload: Record<string, unknown> = {}) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ event, payload }));
    }
  }, []);

  return { sendMessage };
}
