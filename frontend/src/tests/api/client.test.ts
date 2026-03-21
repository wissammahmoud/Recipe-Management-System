/**
 * Unit tests for the Axios client interceptors.
 *
 * Business requirements covered:
 * - Request interceptor attaches Bearer token when authenticated
 * - Request interceptor skips Authorization header when not authenticated
 * - 401 on login route does NOT trigger token refresh (avoids silent reload)
 * - 401 on register route does NOT trigger token refresh
 * - 401 on a protected route DOES trigger refresh, sets new token, retries
 * - Failed refresh clears auth state (clearAuth called)
 * - Non-401 errors are passed through unchanged
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import axios from "axios";
import MockAdapter from "axios-mock-adapter";

// Mock the authStore before importing the client
const mockSetToken = vi.fn();
const mockClearAuth = vi.fn();
let mockAccessToken: string | null = null;

vi.mock("@/store/authStore", () => ({
  useAuthStore: {
    getState: () => ({
      accessToken: mockAccessToken,
      setToken: mockSetToken,
      clearAuth: mockClearAuth,
    }),
  },
}));

// Import api AFTER mocking the store
const { default: api } = await import("@/api/client");

// Apply mock adapter to the api instance (not default axios)
const mock = new MockAdapter(api);

describe("Axios client interceptors", () => {
  beforeEach(() => {
    mock.reset();
    mockSetToken.mockReset();
    mockClearAuth.mockReset();
    mockAccessToken = null;
  });

  // ---------------------------------------------------------------------------
  // Request interceptor
  // ---------------------------------------------------------------------------

  it("attaches Authorization header when accessToken is set", async () => {
    mockAccessToken = "valid-token-abc";

    let capturedAuthHeader: string | undefined;
    mock.onGet("/api/v1/recipes").reply((config) => {
      capturedAuthHeader = config.headers?.["Authorization"] as string;
      return [200, { items: [] }];
    });

    await api.get("/api/v1/recipes");
    expect(capturedAuthHeader).toBe("Bearer valid-token-abc");
  });

  it("omits Authorization header when not authenticated", async () => {
    mockAccessToken = null;

    let capturedAuthHeader: string | undefined = "sentinel";
    mock.onGet("/api/v1/recipes").reply((config) => {
      capturedAuthHeader = config.headers?.["Authorization"] as string | undefined;
      return [200, { items: [] }];
    });

    await api.get("/api/v1/recipes");
    expect(capturedAuthHeader).toBeUndefined();
  });

  // ---------------------------------------------------------------------------
  // Response interceptor — auth routes bypass
  // ---------------------------------------------------------------------------

  it("401 on /auth/login does NOT trigger refresh (propagates error)", async () => {
    mockAccessToken = null;
    mock.onPost("/api/v1/auth/login").reply(401, { detail: "Invalid credentials" });

    await expect(
      api.post("/api/v1/auth/login", { email: "a@b.com", password: "wrong" })
    ).rejects.toMatchObject({ response: { status: 401 } });

    // Refresh must NOT have been called — clearAuth must NOT have been called
    expect(mockClearAuth).not.toHaveBeenCalled();
  });

  it("401 on /auth/register does NOT trigger refresh", async () => {
    mockAccessToken = null;
    mock.onPost("/api/v1/auth/register").reply(401, { detail: "Unauthorized" });

    await expect(
      api.post("/api/v1/auth/register", { email: "a@b.com", password: "abc", display_name: "A" })
    ).rejects.toMatchObject({ response: { status: 401 } });

    expect(mockClearAuth).not.toHaveBeenCalled();
  });

  // ---------------------------------------------------------------------------
  // Response interceptor — protected route 401 triggers refresh
  // ---------------------------------------------------------------------------

  it("401 on protected route triggers refresh then retries original request", async () => {
    mockAccessToken = "expired-token";

    // First GET returns 401, retry returns 200
    mock
      .onGet("/api/v1/recipes")
      .replyOnce(401)
      .onGet("/api/v1/recipes")
      .reply(200, { items: [] });

    const axiosPostSpy = vi.spyOn(axios, "post").mockResolvedValueOnce({
      data: { access_token: "new-shiny-token" },
    });
    await api.get("/api/v1/recipes");
    expect(mockSetToken).toHaveBeenCalledWith("new-shiny-token");
    axiosPostSpy.mockRestore();
  });

  it("failed refresh clears auth state", async () => {
    mockAccessToken = "expired-token";

    mock.onGet("/api/v1/recipes").reply(401);
    const axiosPostSpy2 = vi.spyOn(axios, "post").mockRejectedValueOnce(new Error("Refresh failed"));
    await expect(api.get("/api/v1/recipes")).rejects.toBeDefined();
    expect(mockClearAuth).toHaveBeenCalled();
    axiosPostSpy2.mockRestore();
  });

  // ---------------------------------------------------------------------------
  // Non-401 errors pass through unchanged
  // ---------------------------------------------------------------------------

  it("404 errors are passed through without refresh attempt", async () => {
    mockAccessToken = "valid-token";
    mock.onGet("/api/v1/recipes/nonexistent-id").reply(404, { detail: "Recipe not found" });

    await expect(api.get("/api/v1/recipes/nonexistent-id")).rejects.toMatchObject({
      response: { status: 404 },
    });

    expect(mockClearAuth).not.toHaveBeenCalled();
  });

  it("422 validation errors are passed through without refresh attempt", async () => {
    mockAccessToken = "valid-token";
    mock.onPost("/api/v1/recipes").reply(422, { detail: "Validation error" });

    await expect(api.post("/api/v1/recipes", {})).rejects.toMatchObject({
      response: { status: 422 },
    });

    expect(mockSetToken).not.toHaveBeenCalled();
  });

  it("500 server errors are passed through without refresh attempt", async () => {
    mockAccessToken = "valid-token";
    mock.onGet("/api/v1/recipes").reply(500, { detail: "Internal Server Error" });

    await expect(api.get("/api/v1/recipes")).rejects.toMatchObject({
      response: { status: 500 },
    });

    expect(mockClearAuth).not.toHaveBeenCalled();
  });
});
