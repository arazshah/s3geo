import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import Workspace from "./Workspace";
afterEach(cleanup);
test("private workspace previews owned IDs with CSRF and shows a real plan", async () => {
  const user = userEvent.setup();
  const fetch = vi.fn().mockImplementation(async (path: string) => ({
    ok: true,
    status: 200,
    json: async () =>
      path === "/api/v1/capabilities"
        ? { operations: ["area_perimeter"], planned_enabled: false }
        : path === "/api/v1/projects"
          ? [{ id: "p1", data: { name: "My project" } }]
          : path.endsWith("/content")
            ? { type: "FeatureCollection", features: [] }
            : path.includes("/data-sources")
              ? [{ id: "d1", data: { name: "Parcels", feature_count: 2 } }]
              : path === "/api/v1/planner/intent"
                ? {
                    supported: true,
                    operations: ["area_perimeter"],
                    warnings: [],
                  }
                : [],
  }));
  vi.stubGlobal("fetch", fetch);
  render(<Workspace me={{ user_id: "u1", csrf_token: "csrf", scopes: [] }} />);
  await screen.findByRole("option", { name: "My project" });
  await user.selectOptions(screen.getByLabelText("Current project"), "p1");
  await screen.findByText("Parcels");
  await user.click(screen.getByRole("checkbox"));
  await user.type(screen.getByLabelText("Analysis request"), "Measure parcels");
  await user.click(
    screen.getByRole("button", { name: "Review analysis plan" }),
  );
  await waitFor(() => expect(screen.getByText("Plan preview")).toBeVisible());
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/planner/intent",
    expect.objectContaining({
      method: "POST",
      headers: expect.objectContaining({ "X-CSRF-Token": "csrf" }),
      body: expect.stringContaining('"dataset_ids":["d1"]'),
    }),
  );
});

test("disabled cloud operations cannot submit a job", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (path: string) => ({
      ok: true,
      status: 200,
      json: async () =>
        path === "/api/v1/capabilities"
          ? { operations: [], planned_enabled: false }
          : [],
    })),
  );
  render(<Workspace me={{ user_id: "u1", csrf_token: "csrf", scopes: [] }} />);
  expect(
    await screen.findByText("This operation is disabled by service policy."),
  ).toBeVisible();
  expect(
    screen.getByRole("option", { name: /Planned workflow/ }),
  ).toBeDisabled();
  expect(screen.getByRole("button", { name: "Run analysis" })).toBeDisabled();
});
