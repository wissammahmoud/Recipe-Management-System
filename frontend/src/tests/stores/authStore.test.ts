/**
 * Unit tests for the Zustand auth store.
 *
 * Business requirements covered:
 * - Initial state is unauthenticated
 * - setAuth populates user + token + isAuthenticated flag
 * - setToken updates only the access token (keeps user intact)
 * - clearAuth resets all state to unauthenticated
 * - Access token is kept in memory (Zustand), NOT in localStorage
 */
import { describe, it, expect, beforeEach } from "vitest";
import { useAuthStore } from "@/store/authStore";

const FAKE_USER = {
  id: "user-uuid-123",
  email: "alice@example.com",
  display_name: "Alice",
  created_at: "2024-01-01T00:00:00Z",
};

const FAKE_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.test.sig";

describe("useAuthStore", () => {
  beforeEach(() => {
    // Reset store state between tests
    useAuthStore.setState({
      user: null,
      accessToken: null,
      isAuthenticated: false,
    });
  });

  // ---------------------------------------------------------------------------
  // Initial state
  // ---------------------------------------------------------------------------

  it("has unauthenticated initial state", () => {
    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.accessToken).toBeNull();
    expect(state.isAuthenticated).toBe(false);
  });

  // ---------------------------------------------------------------------------
  // setAuth
  // ---------------------------------------------------------------------------

  it("setAuth sets user, token, and isAuthenticated=true", () => {
    useAuthStore.getState().setAuth(FAKE_USER, FAKE_TOKEN);

    const state = useAuthStore.getState();
    expect(state.user).toEqual(FAKE_USER);
    expect(state.accessToken).toBe(FAKE_TOKEN);
    expect(state.isAuthenticated).toBe(true);
  });

  it("setAuth stores email and display_name correctly", () => {
    useAuthStore.getState().setAuth(FAKE_USER, FAKE_TOKEN);

    const { user } = useAuthStore.getState();
    expect(user?.email).toBe("alice@example.com");
    expect(user?.display_name).toBe("Alice");
  });

  it("does NOT store token in localStorage (security requirement)", () => {
    useAuthStore.getState().setAuth(FAKE_USER, FAKE_TOKEN);
    // Access token must NEVER be in localStorage — security requirement
    expect(localStorage.getItem("accessToken")).toBeNull();
    expect(localStorage.getItem("token")).toBeNull();
    expect(localStorage.getItem("access_token")).toBeNull();
  });

  // ---------------------------------------------------------------------------
  // setToken
  // ---------------------------------------------------------------------------

  it("setToken updates access token without touching user", () => {
    useAuthStore.getState().setAuth(FAKE_USER, FAKE_TOKEN);

    const newToken = "new-rotated-token-xyz";
    useAuthStore.getState().setToken(newToken);

    const state = useAuthStore.getState();
    expect(state.accessToken).toBe(newToken);
    expect(state.user).toEqual(FAKE_USER);  // user unchanged
    expect(state.isAuthenticated).toBe(true);
  });

  it("setToken works even before setAuth (for token rotation flow)", () => {
    const newToken = "rotated-token";
    useAuthStore.getState().setToken(newToken);

    expect(useAuthStore.getState().accessToken).toBe(newToken);
  });

  // ---------------------------------------------------------------------------
  // clearAuth
  // ---------------------------------------------------------------------------

  it("clearAuth resets all state to unauthenticated", () => {
    useAuthStore.getState().setAuth(FAKE_USER, FAKE_TOKEN);
    useAuthStore.getState().clearAuth();

    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.accessToken).toBeNull();
    expect(state.isAuthenticated).toBe(false);
  });

  it("clearAuth is idempotent — calling twice is safe", () => {
    useAuthStore.getState().clearAuth();
    useAuthStore.getState().clearAuth();

    const state = useAuthStore.getState();
    expect(state.isAuthenticated).toBe(false);
    expect(state.user).toBeNull();
  });

  // ---------------------------------------------------------------------------
  // State consistency
  // ---------------------------------------------------------------------------

  it("replacing auth (re-login) overwrites previous user", () => {
    const user1 = { ...FAKE_USER, email: "user1@example.com" };
    const user2 = { ...FAKE_USER, id: "user2-uuid", email: "user2@example.com" };

    useAuthStore.getState().setAuth(user1, "token1");
    useAuthStore.getState().setAuth(user2, "token2");

    const state = useAuthStore.getState();
    expect(state.user?.email).toBe("user2@example.com");
    expect(state.accessToken).toBe("token2");
  });
});
