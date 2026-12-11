import { useEffect, useState } from "react";
import RasterMap from "./RasterMap";
import { request, type Me, type Key, SCOPES } from "./api";
export function Account({ me }: { me: Me }) {
  const [connections, setConnections] = useState(""),
    [keys, setKeys] = useState<Key[]>([]),
    [usage, setUsage] = useState(0),
    [limit, setLimit] = useState<number | null>(null),
    [name, setName] = useState(""),
    [secret, setSecret] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    request<{ manage_url: string }>("/account/connections")
      .then((r) => setConnections(r.manage_url))
      .catch((e) => setError(e.message));
    request<Key[]>("/account/tokens")
      .then(setKeys)
      .catch((e) => setError(e.message));
    request<{ bytes: number; limit_bytes?: number }>("/account/usage")
      .then((r) => {
        setUsage(Number(r.bytes));
        setLimit(r.limit_bytes ?? null);
      })
      .catch((e) => setError(e.message));
  }, []);
  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSecret("");
    try {
      const r = await request<Key & { token: string }>(
        "/account/tokens",
        "POST",
        { name, scopes: SCOPES },
        me.csrf_token,
      );
      setSecret(r.token);
      setKeys(await request<Key[]>("/account/tokens"));
      setName("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function revoke(id: string) {
    try {
      await request(
        "/account/tokens/" + id,
        "DELETE",
        undefined,
        me.csrf_token,
      );
      setKeys(await request<Key[]>("/account/tokens"));
      setSecret("");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <>
      <section className="public-panel">
        <h2>Your account</h2>
        <p>
          User ID: <code dir="ltr">{me.user_id}</code>
        </p>
        <p>
          Storage used: {(usage / 1024 / 1024).toFixed(1)} MB
          {limit !== null ? ` of ${(limit / 1024 / 1024).toFixed(0)} MB` : ""}
        </p>
        <meter
          aria-label="Storage usage"
          min="0"
          max={limit || Math.max(usage, 1)}
          value={usage}
        />
        <p>
          OAuth connections do not need a personal token. Manage OAuth grants in
          your identity account; issued access tokens last up to five minutes.
        </p>
        {connections && (
          <a href={connections}>
            Manage OAuth connections and account security
          </a>
        )}
      </section>
      <section className="public-panel">
        <h2>Personal tokens</h2>
        {error && <p role="alert">{error}</p>}
        <form onSubmit={create}>
          <label htmlFor="key-name">Token name</label>
          <input
            id="key-name"
            required
            maxLength={100}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <p>
            Valid for 30 days. Access your projects, datasets and analyses.
            Tokens cannot administer your account.
          </p>
          <button disabled={busy}>Create personal token</button>
        </form>
        {secret && (
          <div role="status" className="secret-panel">
            <p>This token is shown only once. Store it securely.</p>
            <textarea
              dir="ltr"
              aria-label="New personal token"
              readOnly
              value={secret}
            />
            <button onClick={() => setSecret("")}>Hide token</button>
          </div>
        )}
        {!keys.length ? (
          <p>No personal tokens yet.</p>
        ) : (
          <ul className="plain-list">
            {keys.map((key) => (
              <li key={key.id}>
                <span>
                  {key.name} ·{" "}
                  {key.revoked_at
                    ? "Revoked"
                    : "Until " +
                      new Date(key.expires_at).toLocaleDateString("en-US")}
                </span>
                {!key.revoked_at && (
                  <button onClick={() => revoke(key.id)}>
                    Revoke {key.name}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
export function Result({ jobId }: { jobId: string }) {
  const [result, setResult] = useState<{
      summary: string;
      artifacts: { download_url: string; name: string }[];
    } | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    request<{
      summary: string;
      artifacts: { download_url: string; name: string }[];
    }>("/analysis-jobs/" + encodeURIComponent(jobId) + "/results")
      .then(setResult)
      .catch((e) => setError(e.message));
  }, [jobId]);
  return (
    <section className="public-panel">
      {error ? (
        <p role="alert">{error}</p>
      ) : !result ? (
        <p role="status">Loading…</p>
      ) : (
        <>
          <p>{result.summary}</p>
          {result.artifacts.map((a) => (
            <p key={a.name}>
              <a href={a.download_url}>Download {a.name}</a>
            </p>
          ))}
          <ResultMap jobId={jobId} />
        </>
      )}
    </section>
  );
}
import { useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
function ResultMap({ jobId }: { jobId: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  const [raw, setRaw] = useState<Record<string, unknown> | null>(null);
  const [tab, setTab] = useState("map");
  useEffect(() => {
    let active = true;
    request<Record<string, unknown>>(
      "/analysis-jobs/" + encodeURIComponent(jobId) + "/files/result.json",
    )
      .then((value) => {
        if (active) setRaw(value);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [jobId]);
  const geojson = raw?.geojson as GeoJSON.FeatureCollection | undefined;
  useEffect(() => {
    if (tab !== "map" || !geojson || !ref.current) return;
    const map = L.map(ref.current);
    const layer = L.geoJSON(geojson, {
      style: { color: "#0a6e8a", weight: 2, fillOpacity: 0.2 },
    }).addTo(map);
    const bounds = layer.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.1));
    else map.setView([0, 0], 2);
    return () => {
      map.remove();
    };
  }, [geojson, tab]);
  const features = geojson?.features?.slice(0, 100) || [];
  const columns = [
    ...new Set(features.flatMap((f) => Object.keys(f.properties || {}))),
  ].slice(0, 8);
  return (
    <>
      <div className="work-tabs" role="tablist" aria-label="Result view">
        {["map", "table", "execution"].map((name) => (
          <button
            key={name}
            role="tab"
            aria-selected={tab === name}
            onClick={() => setTab(name)}
          >
            {name === "execution"
              ? "Execution evidence"
              : name === "map"
                ? "Map"
                : "Attribute table"}
          </button>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      {!raw && !error && <p role="status">Loading output evidence…</p>}
      {raw && tab === "map" && Boolean(raw.raster_bounds) && (
        <RasterMap
          url={
            "/api/v1/analysis-jobs/" +
            encodeURIComponent(jobId) +
            "/files/preview.png"
          }
          bounds={raw.raster_bounds}
          name="Analysis output"
        />
      )}
      {raw && tab === "execution" && (
        <>
          <p>
            Original engine output. Availability of execution steps and
            provenance depends on the operation.
          </p>
          <pre>{JSON.stringify(raw, null, 2)}</pre>
        </>
      )}
      {raw &&
        !raw.raster_bounds &&
        tab === "map" &&
        (geojson ? (
          <>
            <p>
              Output geometry. No external basemap is loaded to preserve data
              privacy.
            </p>
            <div
              ref={ref}
              className="result-map"
              role="region"
              aria-label="Result map"
            />
          </>
        ) : (
          <p>
            This result does not contain vector geometry for an inline map.
            Inspect the available files and execution evidence.
          </p>
        ))}
      {raw &&
        tab === "table" &&
        (features.length ? (
          <>
            <p>
              Showing {features.length} of {geojson!.features.length} features,
              with up to eight attribute columns.
            </p>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Geometry</th>
                    {columns.map((c) => (
                      <th key={c}>{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {features.map((f, i) => (
                    <tr key={i}>
                      <td>{f.geometry?.type || "Empty"}</td>
                      {columns.map((c) => (
                        <td key={c}>
                          {typeof f.properties?.[c] === "object"
                            ? JSON.stringify(f.properties?.[c])
                            : String(f.properties?.[c] ?? "—")}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p>
            No vector attributes were returned. Download any tabular artifacts
            above.
          </p>
        ))}
    </>
  );
}
