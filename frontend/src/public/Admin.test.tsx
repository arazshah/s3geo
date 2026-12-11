import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import Admin from "./Admin";
afterEach(cleanup);
const me = { user_id: "owner", csrf_token: "csrf", scopes: [] };
test("admin settings require review and retain draft when revision is stale", async () => {
  const user = userEvent.setup();
  const fetch = vi
    .fn()
    .mockImplementation(async (path: string, options?: RequestInit) => {
      if (options?.method === "PUT") return { ok: false, status: 409 };
      return {
        ok: true,
        status: 200,
        json: async () =>
          path === "/api/v1/admin/me"
            ? { role: "owner", permissions: [] }
            : path === "/api/v1/admin/settings"
              ? [
                  {
                    section: "storage",
                    revision: 4,
                    value: { quota_bytes: 1000 },
                    application_mode: "next_job",
                  },
                ]
              : { users: 1, jobs: [], worker_status: "not_observed" },
      };
    });
  vi.stubGlobal("fetch", fetch);
  render(<Admin me={me} loading={false} />);
  await user.click(
    await screen.findByRole("button", { name: "Storage & quotas" }),
  );
  const editor = await screen.findByLabelText("Policy values (JSON)");
  await user.clear(editor);
  await user.paste('{"quota_bytes":2000}');
  await user.type(screen.getByLabelText("Reason for change"), "Quota increase");
  expect(
    screen.queryByRole("button", { name: "Apply new revision" }),
  ).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Review changes" }));
  await user.click(screen.getByRole("button", { name: "Apply new revision" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "This record changed",
  );
  expect(editor).toHaveValue('{"quota_bytes":2000}');
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/admin/settings/storage",
    expect.objectContaining({
      body: expect.stringContaining('"expected_revision":4'),
      headers: expect.objectContaining({ "X-CSRF-Token": "csrf" }),
    }),
  );
});

test("owner quota reset sends explicit null only after reviewing the diff", async () => {
  const user = userEvent.setup();
  const fetch = vi
    .fn()
    .mockImplementation(async (path: string, options?: RequestInit) =>
      options?.method === "PATCH"
        ? { ok: true, status: 200, json: async () => ({ ok: true }) }
        : {
            ok: true,
            status: 200,
            json: async () =>
              path === "/api/v1/admin/me"
                ? { role: "owner", permissions: [] }
                : path === "/api/v1/admin/users"
                  ? [
                      {
                        id: "member-a",
                        role: "member",
                        disabled_at: null,
                        created_at: "2026-01-01",
                        quota_bytes: 2097152,
                      },
                    ]
                  : { users: 1, jobs: [], worker_status: "not_observed" },
          },
    );
  vi.stubGlobal("fetch", fetch);
  render(<Admin me={me} loading={false} />);
  await user.click(
    await screen.findByRole("button", { name: "Users & access" }),
  );
  await user.click(
    await screen.findByRole("button", { name: "Review access" }),
  );
  await user.selectOptions(
    screen.getByLabelText("Storage quota policy"),
    "inherit",
  );
  await user.type(
    screen.getByLabelText("Reason for audit"),
    "Use global quota",
  );
  await user.click(
    screen.getByRole("button", { name: "Review access changes" }),
  );
  expect(screen.getByText("2 MiB → Inherited global quota")).toBeVisible();
  expect(
    fetch.mock.calls.some(
      ([, options]) => (options as RequestInit | undefined)?.method === "PATCH",
    ),
  ).toBe(false);
  await user.click(
    screen.getByRole("button", { name: "Confirm access changes" }),
  );
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/admin/users/member-a",
    expect.objectContaining({
      method: "PATCH",
      body: expect.stringContaining('"quota_bytes":null'),
    }),
  );
});
test("keeping quota omits the field and custom MiB converts to bytes", async () => {
  const user = userEvent.setup();
  const fetch = vi
    .fn()
    .mockImplementation(async (path: string, options?: RequestInit) => ({
      ok: true,
      status: 200,
      json: async () =>
        options?.method === "PATCH"
          ? { ok: true }
          : path === "/api/v1/admin/me"
            ? { role: "owner", permissions: [] }
            : path === "/api/v1/admin/users"
              ? [
                  {
                    id: "member-a",
                    role: "member",
                    disabled_at: null,
                    created_at: "2026-01-01",
                    quota_bytes: null,
                  },
                ]
              : { users: 1, jobs: [], worker_status: "not_observed" },
    }));
  vi.stubGlobal("fetch", fetch);
  render(<Admin me={me} loading={false} />);
  await user.click(
    await screen.findByRole("button", { name: "Users & access" }),
  );
  await user.click(
    await screen.findByRole("button", { name: "Review access" }),
  );
  await user.type(
    screen.getByLabelText("Reason for audit"),
    "Keep existing policy",
  );
  await user.click(
    screen.getByRole("button", { name: "Review access changes" }),
  );
  await user.click(
    screen.getByRole("button", { name: "Confirm access changes" }),
  );
  const preserved = fetch.mock.calls.find(
    ([, options]) => options?.method === "PATCH",
  );
  expect(JSON.parse(preserved![1]!.body as string)).not.toHaveProperty(
    "quota_bytes",
  );
  await user.click(
    await screen.findByRole("button", { name: "Review access" }),
  );
  await user.selectOptions(
    screen.getByLabelText("Storage quota policy"),
    "custom",
  );
  const input = screen.getByLabelText("Storage quota (MiB)");
  expect(input).toHaveAttribute("min", "1");
  expect(input).toHaveAttribute("max", "1048576");
  await user.clear(input);
  await user.type(input, "512");
  await user.type(
    screen.getByLabelText("Reason for audit"),
    "Set bounded quota",
  );
  await user.click(
    screen.getByRole("button", { name: "Review access changes" }),
  );
  expect(screen.getByText("Inherited global quota → 512 MiB")).toBeVisible();
  await user.click(
    screen.getByRole("button", { name: "Confirm access changes" }),
  );
  const writes = fetch.mock.calls.filter(
    ([, options]) => options?.method === "PATCH",
  );
  expect(JSON.parse(writes[1][1]!.body as string)).toHaveProperty(
    "quota_bytes",
    536870912,
  );
});
