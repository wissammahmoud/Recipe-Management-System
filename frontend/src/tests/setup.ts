/**
 * Vitest global test setup.
 * Imported before every test file via vite.config.ts `test.setupFiles`.
 */
import "@testing-library/jest-dom";

// Set a valid base URL so axios can construct same-origin checks correctly.
Object.defineProperty(window, "location", {
  writable: true,
  value: {
    href: "http://localhost/",
    origin: "http://localhost",
    pathname: "/",
    search: "",
    hash: "",
    hostname: "localhost",
    protocol: "http:",
    port: "",
  },
});
