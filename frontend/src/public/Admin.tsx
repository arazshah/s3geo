import IntegrationSettings from './IntegrationSettings';
import { useEffect, useState } from "react";
import { request, type Me } from "./api";
type AdminIdentity = { role: string; permissions: string[] };
type Setting = {
  section: string;
  revision: number;
  value: Record<string, unknown>;
  application_mode: string;
};
type User = {
  quota_bytes?: number | null;
  id: string;
  role: string;
  disabled_at: string | null;
  created_at: string;
};
type AdminJob = {
  id: string;
  owner_id: string;
  project_id: string;
  status: string;
  error_code?: string;
  created_at: string;
};
type Audit = {
  id: string;
  actor_id: string;
  action: string;
  target: string;
  revision?: number;
  reason: string;
  outcome: string;
  created_at: string;
};
const sections = [
  ["overview", "Overview"],
  ["users", "Users & access"],
  ["storage", "Storage & quotas"],
  ["capabilities", "Capabilities & plugins"],
  ["execution", "Models & execution"],
  ["llm", "LLM provider credentials"],
  ["smtp", "SMTP & email"],
  ["s3", "S3 connection"],
  ["jobs", "Jobs & results"],
  ["mcp", "MCP & API"],
  ["connectors", "Connectors"],
  ["website", "Website & docs"],
  ["audit", "Audit & operations"],
];
export default function Admin({
  me,
  loading,
}: {
  me: Me | null;
  loading: boolean;
}) {
  const [identity, setIdentity] = useState<AdminIdentity | null>(null),
    [section, setSection] = useState("overview"),
    [error, setError] = useState(""),
    [pending, setPending] = useState(true);
  useEffect(() => {
    if (!me) return;
    let active = true;
    request<AdminIdentity>("/admin/me")
      .then((x) => {
        if (active) setIdentity(x);
      })
      .catch((e) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setPending(false);
      });
    return () => {
      active = false;
    };
  }, [me]);
  if (loading || (me && pending))
    return <p role="status">Verifying administrative session…</p>;
  if (!identity)
    return (
      <section className="public-panel">
        <h1>Administration</h1>
        <p role="alert">
          {error || "An authorized administrative browser session is required."}
        </p>
        <p>Personal analysis tokens cannot access this console.</p>
        <a className="primary-link" href="/api/v1/auth/login?return_to=/admin">
          Sign in
        </a>
      </section>
    );
  return (
    <div className="admin-layout">
      <aside>
        <p className="eyebrow">CONTROL CENTER</p>
        <nav className="admin-nav" aria-label="Administration sections">
          {sections.map(([key, label]) => (
            <button
              key={key}
              aria-current={section === key ? "page" : undefined}
              onClick={() => setSection(key)}
            >
              {label}
            </button>
          ))}
        </nav>
        <p className="small">{identity.role} session</p>
      </aside>
      <section className="admin-content">
        <p className="eyebrow">ADMINISTRATION / {section.toUpperCase()}</p>
        <h1>{sections.find((s) => s[0] === section)?.[1]}</h1>
        {section === "llm" || section === "smtp" || section === "s3" ? (
          <IntegrationSettings key={section} section={section} csrf={me!.csrf_token} owner={identity.role === "owner"} />
        ) : section === "overview" ? (
          <Overview />
        ) : section === "users" ? (
          <Users csrf={me!.csrf_token} canEdit={identity.role === "owner"} />
        ) : section === "jobs" ? (
          <Jobs csrf={me!.csrf_token} />
        ) : section === "audit" ? (
          <AuditLog />
        ) : (
          <Settings
            key={section}
            section={section}
            csrf={me!.csrf_token}
            role={identity.role}
          />
        )}
      </section>
    </div>
  );
}
function Overview() {
  const [data, setData] = useState<{
      users: number;
      jobs: { status: string; count: number }[];
      worker_status: string;
    } | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    request<typeof data>("/admin/overview")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <>
      {error && <p role="alert">{error}</p>}
      {data ? (
        <>
          <div className="metrics">
            <div className="metric">
              <span>Product users</span>
              <strong>{data.users}</strong>
            </div>
            {data.jobs.map((j) => (
              <div className="metric" key={j.status}>
                <span>{j.status} jobs</span>
                <strong>{j.count}</strong>
              </div>
            ))}
          </div>
          <section className="public-panel">
            <h2>Service observation</h2>
            <p>
              Worker heartbeat:{" "}
              <strong>{data.worker_status.replaceAll("_", " ")}</strong>
            </p>
            <p>
              Queue totals reflect stored jobs. Heartbeat and infrastructure
              health require operational monitoring; configuration alone does
              not establish service health.
            </p>
          </section>
        </>
      ) : (
        !error && <p role="status">Loading service observations…</p>
      )}
    </>
  );
}
function Users({ csrf, canEdit }: { csrf: string; canEdit: boolean }) {
  const [users, setUsers] = useState<User[]>([]),
    [error, setError] = useState(""),
    [search, setSearch] = useState(""),
    [target, setTarget] = useState<User | null>(null),
    [role, setRole] = useState("member"),
    [disabled, setDisabled] = useState(false),
    [reason, setReason] = useState(""),
    [busy, setBusy] = useState(false),
    [quotaMode, setQuotaMode] = useState("preserve"),
    [quotaMiB, setQuotaMiB] = useState("1024"),
    [review, setReview] = useState(false);
  const load = () =>
    request<User[]>("/admin/users")
      .then(setUsers)
      .catch((e) => setError(e.message));
  useEffect(() => {
    void load();
  }, []);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!target) return;
    if (!review) {
      setReview(true);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await request(
        "/admin/users/" + encodeURIComponent(target.id),
        "PATCH",
        {
          role,
          disabled,
          reason,
          ...(quotaMode === "inherit"
            ? { quota_bytes: null }
            : quotaMode === "custom"
              ? { quota_bytes: Math.round(Number(quotaMiB) * 1048576) }
              : {}),
        },
        csrf,
      );
      setTarget(null);
      setReason("");
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {error && <p role="alert">{error}</p>}
      <label htmlFor="user-search">Filter users by ID</label>
      <input
        id="user-search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>User</th>
              <th>Role</th>
              <th>Status</th>
              <th>Storage quota</th>
              <th>Access</th>
            </tr>
          </thead>
          <tbody>
            {users
              .filter((u) => u.id.includes(search))
              .map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <td>{u.role}</td>
                  <td>{u.disabled_at ? "Disabled" : "Enabled"}</td>
                  <td>
                    {u.quota_bytes == null
                      ? "Inherited global quota"
                      : `${u.quota_bytes / 1048576} MiB`}
                  </td>
                  <td>
                    <button
                      disabled={!canEdit}
                      onClick={() => {
                        setTarget(u);
                        setQuotaMode("preserve");
                        setQuotaMiB(
                          String((u.quota_bytes ?? 1073741824) / 1048576),
                        );
                        setReview(false);
                        setReason("");
                        setRole(u.role);
                        setDisabled(Boolean(u.disabled_at));
                      }}
                    >
                      Review access
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {!users.length && <p>No users returned.</p>}
      {!canEdit && <p>Role and account access changes require an owner.</p>}
      {target && (
        <form
          className="public-panel"
          onSubmit={save}
          onChange={() => setReview(false)}
        >
          <h2>Change access</h2>
          <p>{target.id}</p>
          <label htmlFor="user-role">Product role</label>
          <select
            id="user-role"
            value={role}
            onChange={(e) => setRole(e.target.value)}
          >
            {["member", "operator", "administrator", "owner"].map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
          <label htmlFor="user-disabled">Account access</label>
          <select
            id="user-disabled"
            value={disabled ? "disabled" : "enabled"}
            onChange={(e) => setDisabled(e.target.value === "disabled")}
          >
            <option value="enabled">Enabled</option>
            <option value="disabled">Disabled</option>
          </select>
          <label htmlFor="user-quota-mode">Storage quota policy</label>
          <select
            id="user-quota-mode"
            value={quotaMode}
            onChange={(e) => setQuotaMode(e.target.value)}
          >
            <option value="preserve">Keep current quota</option>
            <option value="inherit">Reset to inherited global quota</option>
            <option value="custom">Set a per-user quota</option>
          </select>
          {quotaMode === "custom" && (
            <>
              <label htmlFor="user-quota">Storage quota (MiB)</label>
              <input
                id="user-quota"
                type="number"
                min="1"
                max="1048576"
                step="1"
                required
                value={quotaMiB}
                onChange={(e) => setQuotaMiB(e.target.value)}
              />
              <p>1 MiB to 1 TiB. Global safety limits remain in effect.</p>
            </>
          )}
          <label htmlFor="user-reason">Reason for audit</label>
          <input
            id="user-reason"
            required
            minLength={3}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <p>
            Review the role and status above. The server protects the last
            active owner.
          </p>
          {review && (
            <section className="review-panel">
              <h3>Confirm access changes</h3>
              <p>
                Role: {target.role} → {role}
              </p>
              <p>
                Access: {target.disabled_at ? "Disabled" : "Enabled"} →{" "}
                {disabled ? "Disabled" : "Enabled"}
              </p>
              <p>
                {target.quota_bytes == null
                  ? "Inherited global quota"
                  : `${target.quota_bytes / 1048576} MiB`}{" "}
                →{" "}
                {quotaMode === "preserve"
                  ? "Unchanged"
                  : quotaMode === "inherit"
                    ? "Inherited global quota"
                    : `${quotaMiB} MiB`}
              </p>
              <p>Reason: {reason}</p>
            </section>
          )}
          <div className="actions">
            <button disabled={busy}>
              {review ? "Confirm access changes" : "Review access changes"}
            </button>
            <button type="button" onClick={() => setTarget(null)}>
              Dismiss
            </button>
          </div>
        </form>
      )}
    </>
  );
}
function Jobs({ csrf }: { csrf: string }) {
  const [jobs, setJobs] = useState<AdminJob[]>([]),
    [error, setError] = useState(""),
    [filter, setFilter] = useState(""),
    [target, setTarget] = useState(""),
    [reason, setReason] = useState(""),
    [busy, setBusy] = useState(false);
  const load = () =>
    request<AdminJob[]>("/admin/jobs")
      .then(setJobs)
      .catch((e) => setError(e.message));
  useEffect(() => {
    void load();
  }, []);
  async function cancel(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await request(
        "/admin/jobs/" + encodeURIComponent(target) + "/cancel",
        "POST",
        { reason },
        csrf,
      );
      setTarget("");
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {error && <p role="alert">{error}</p>}
      <div className="inline-form">
        <select
          aria-label="Job status filter"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="">All statuses</option>
          {["queued", "running", "succeeded", "failed", "cancelled"].map(
            (x) => (
              <option key={x}>{x}</option>
            ),
          )}
        </select>
        <button onClick={load}>Refresh</button>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Job</th>
              <th>Owner</th>
              <th>Status</th>
              <th>Failure</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {jobs
              .filter((j) => !filter || j.status === filter)
              .map((j) => (
                <tr key={j.id}>
                  <td>{j.id}</td>
                  <td>{j.owner_id}</td>
                  <td>{j.status}</td>
                  <td>{j.error_code || "—"}</td>
                  <td>
                    {["queued", "running"].includes(j.status) && (
                      <button onClick={() => setTarget(j.id)}>Cancel</button>
                    )}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {!jobs.length && <p>No jobs returned.</p>}
      {target && (
        <form className="public-panel" onSubmit={cancel}>
          <h2>Cancel job</h2>
          <p>{target}</p>
          <label htmlFor="cancel-reason">Reason for audit</label>
          <input
            id="cancel-reason"
            minLength={3}
            required
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <button disabled={busy}>Confirm cancellation</button>
        </form>
      )}
    </>
  );
}
function Settings({
  section,
  csrf,
  role,
}: {
  section: string;
  csrf: string;
  role: string;
}) {
  const [setting, setSetting] = useState<Setting | null>(null),
    [draft, setDraft] = useState(""),
    [reason, setReason] = useState(""),
    [error, setError] = useState(""),
    [review, setReview] = useState(false),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const canEdit =
    role === "owner" || (role === "administrator" && section !== "storage");
  const fields: Record<string, { key: string; label: string; type: "number" | "text" | "checkbox" | "list" }[]> = {
    storage: [{ key: "quota_bytes", label: "Storage quota (bytes)", type: "number" }, { key: "max_upload_bytes", label: "Maximum upload (bytes)", type: "number" }, { key: "retention_days", label: "Retention (days)", type: "number" }],
    execution: [{ key: "timeout_seconds", label: "Job timeout (seconds)", type: "number" }, { key: "llm_enabled", label: "Enable model planning", type: "checkbox" }, { key: "model_requests_per_day", label: "Model requests per user per day", type: "number" }, { key: "model", label: "Model", type: "text" }, { key: "max_queued_per_user", label: "Maximum queued jobs per user", type: "number" }],
    capabilities: [{ key: "enabled", label: "Enabled operations", type: "list" }, { key: "disabled_capabilities", label: "Disabled capabilities (comma separated)", type: "list" }],
    mcp: [{ key: "enabled", label: "Enable MCP", type: "checkbox" }, { key: "allow_analysis", label: "Allow analysis through MCP", type: "checkbox" }],
    connectors: [{ key: "external_enabled", label: "External connectors", type: "checkbox" }],
    website: [{ key: "announcement", label: "Announcement", type: "text" }, { key: "maintenance_notice", label: "Maintenance notice", type: "text" }],
  };
  const values = draft ? JSON.parse(draft) as Record<string, unknown> : {};
  function updateField(key: string, value: unknown) {
    setDraft(JSON.stringify({ ...values, [key]: value }));
    setReview(false);
    setMessage("");
  }
  useEffect(() => {
    let active = true;
    request<Setting[]>("/admin/settings")
      .then((values) => {
        if (!active) return;
        const value = values.find((s) => s.section === section);
        if (!value) {
          setError(
            "This service has no editable settings in the current deployment.",
          );
          return;
        }
        setSetting(value);
        setDraft(JSON.stringify(value.value, null, 2));
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [section]);
  function validate(e: React.FormEvent) {
    e.preventDefault();
    try {
      const value = JSON.parse(draft);
      if (!value || typeof value !== "object" || Array.isArray(value))
        throw new Error("Settings must be a JSON object.");
      setError("");
      setReview(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function apply() {
    if (!setting) return;
    setBusy(true);
    setError("");
    try {
      const next = await request<Setting>(
        "/admin/settings/" + section,
        "PUT",
        {
          expected_revision: setting.revision,
          value: JSON.parse(draft),
          reason,
        },
        csrf,
      );
      setSetting(next);
      setDraft(JSON.stringify(next.value, null, 2));
      setReview(false);
      setReason("");
      setMessage(
        "Revision saved. Application mode: " + next.application_mode + ".",
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      {setting && (
        <form className="public-panel" onSubmit={validate}>
          <h2>Service policy</h2>
          <p>
            Revision {setting.revision} · Application:{" "}
            <strong>{setting.application_mode.replaceAll("_", " ")}</strong>
          </p>
          {section === "execution" && (
            <p>
              Model selection and execution limits apply to new jobs. Provider
              credentials and endpoints remain deployment configuration.
            </p>
          )}
          {section === "storage" && (
            <p>
              Quotas and retention are product policy. Bucket profiles and
              credentials remain deployment configuration; existing objects
              retain their storage location.
            </p>
          )}
          {(fields[section] || []).map(({ key, label, type }) => key === "enabled" ? (
            <fieldset key={key} disabled={!canEdit}>
              <legend>{label}</legend>
              {(["area_perimeter", "buffer", "centroid", "validate_geometry", "planned"] as const).map((operation) => (
                <label key={operation}>
                  <input type="checkbox" checked={Array.isArray(values.enabled) && values.enabled.includes(operation)} onChange={(e) => updateField("enabled", e.target.checked ? [...(values.enabled as string[] || []), operation] : (values.enabled as string[] || []).filter((item) => item !== operation))} />
                  {operation.replaceAll("_", " ")}
                </label>
              ))}
            </fieldset>
          ) : (
            <label key={key}>
              {label}
              {type === "checkbox" ? (
                <input type="checkbox" checked={values[key] === true} disabled={!canEdit || section === "connectors"} onChange={(e) => updateField(key, e.target.checked)} />
              ) : (
                <input type={type === "number" ? "number" : "text"} value={type === "list" ? (Array.isArray(values[key]) ? (values[key] as string[]).join(", ") : "") : String(values[key] ?? "")} readOnly={!canEdit || section === "connectors"} onChange={(e) => updateField(key, type === "number" ? Number(e.target.value) : type === "list" ? e.target.value.split(",").map((item) => item.trim()).filter(Boolean) : e.target.value)} />
              )}
            </label>
          ))}
          <label htmlFor="settings-reason">Reason for change</label>
          <input
            id="settings-reason"
            minLength={3}
            required
            disabled={!canEdit}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <button
            disabled={
              !canEdit ||
              busy ||
              JSON.stringify(values) === JSON.stringify(setting.value)
            }
          >
            Review changes
          </button>
          {!canEdit && <p>Your role has read-only access to this policy.</p>}
          {review && (
            <section className="review-panel">
              <h2>Review before applying</h2>
              <p>
                Save a new revision based on revision {setting.revision}.
                Changes apply {setting.application_mode.replaceAll("_", " ")}.
                Saving does not establish that running services have applied the
                revision.
              </p>
              <details>
                <summary>Current values</summary>
                <pre>{JSON.stringify(setting.value, null, 2)}</pre>
              </details>
              <p>Reason: {reason}</p>
              <button type="button" disabled={busy} onClick={apply}>
                {busy ? "Applying…" : "Apply new revision"}
              </button>
            </section>
          )}
        </form>
      )}
      {section === "storage" && role === "owner" && <StorageTest csrf={csrf} />}
    </>
  );
}
function StorageTest({ csrf }: { csrf: string }) {
  const [message, setMessage] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [reason, setReason] = useState("");
  async function test() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await request<Record<string, unknown>>(
        "/admin/storage/test",
        "POST",
        { reason },
        csrf,
      );
      setMessage(JSON.stringify(result, null, 2));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="public-panel">
      <h2>Configured storage connection</h2>
      <p>
        Test the deployment's active storage adapter. No credentials are
        returned.
      </p>
      <label htmlFor="storage-test-reason">Reason for connection test</label>
      <input
        id="storage-test-reason"
        required
        minLength={3}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
      />
      <button onClick={test} disabled={busy || reason.trim().length < 3}>
        {busy ? "Testing…" : "Test storage connection"}
      </button>
      {message && <pre role="status">{message}</pre>}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
function AuditLog() {
  const [events, setEvents] = useState<Audit[]>([]),
    [error, setError] = useState("");
  useEffect(() => {
    request<Audit[]>("/admin/audit")
      .then(setEvents)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <>
      {error && <p role="alert">{error}</p>}
      <p>Product settings and access changes, with actor and reason.</p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Actor</th>
              <th>Action / target</th>
              <th>Outcome</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>
            {events.map((x) => (
              <tr key={x.id}>
                <td>{new Date(x.created_at).toLocaleString("en-US")}</td>
                <td>{x.actor_id}</td>
                <td>
                  {x.action}
                  <br />
                  {x.target}
                  {x.revision !== null &&
                    x.revision !== undefined &&
                    " · r" + x.revision}
                </td>
                <td>{x.outcome}</td>
                <td>{x.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!events.length && <p>No audit events returned.</p>}
    </>
  );
}
