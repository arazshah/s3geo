import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import PublicApp from "./PublicApp";
afterEach(cleanup);
beforeEach(() => {
  window.history.replaceState({}, "", "/");
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: { code: "unauthenticated" } }),
    }),
  );
});
test("product presents workbench, Python and MCP entry points in English", () => {
  render(<PublicApp />);
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
    "Ask a spatial question.",
  );
  expect(
    screen.getAllByRole("link", { name: /Open workbench/ })[0],
  ).toHaveAttribute("href", "https://live.s3geo.com/");
  expect(screen.getByRole("link", { name: "Use Python" })).toHaveAttribute(
    "href",
    "/developers",
  );
});
test("expired account requires sign in and does not expose tokens", async () => {
  window.history.replaceState({}, "", "/account");
  render(<PublicApp />);
  await waitFor(() =>
    expect(
      screen.getByText("Sign in to your private workspace."),
    ).toBeVisible(),
  );
  expect(screen.queryByText("Create personal token")).not.toBeInTheDocument();
});

test("published site notices render as plain text", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(async (path: string) => ({
        ok: path === "/api/v1/site",
        status: path === "/api/v1/site" ? 200 : 401,
        json: async () => ({
          announcement: "Service announcement",
          maintenance_notice: "Maintenance starts at midnight",
        }),
      })),
  );
  render(<PublicApp />);
  expect(await screen.findByText("Service announcement")).toBeVisible();
  expect(screen.getByText("Maintenance starts at midnight")).toBeVisible();
});
