import { beforeEach, expect, test, vi } from "vitest";
import { request } from "./api";
beforeEach(() => vi.unstubAllGlobals());
test("mutations preserve host session and CSRF without disclosing token in URL", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ id: "job" }),
    });
  vi.stubGlobal("fetch", fetch);
  await request(
    "/analysis-jobs",
    "POST",
    { dataset_ids: ["a"] },
    "csrf-secret",
  );
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/analysis-jobs",
    expect.objectContaining({
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": "csrf-secret",
      },
      body: JSON.stringify({ dataset_ids: ["a"] }),
    }),
  );
});
test("stale revision is reported as a conflict and never as success", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 409 }));
  await expect(
    request("/admin/settings/storage", "PUT", {}, "csrf"),
  ).rejects.toThrow("This record changed. Reload before trying again.");
});
test("no-content responses support deletion", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 204 }));
  await expect(
    request("/account/tokens/id", "DELETE", undefined, "csrf"),
  ).resolves.toBeUndefined();
});
