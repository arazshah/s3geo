import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import RasterMap from "./RasterMap";
import "leaflet/dist/leaflet.css";
import { request, type Me, type Resource, type Job } from "./api";
export default function Workspace({ me }: { me: Me }) {
  const [projects, setProjects] = useState<Resource[]>([]),
    [project, setProject] = useState(""),
    [datasets, setDatasets] = useState<Resource[]>([]),
    [selected, setSelected] = useState<string[]>([]),
    [name, setName] = useState(""),
    [query, setQuery] = useState(""),
    [operation, setOperation] = useState("area_perimeter"),
    [distance, setDistance] = useState(500),
    [job, setJob] = useState<Job | null>(null),
    [jobs, setJobs] = useState<Job[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [tab, setTab] = useState("analysis"),
    [plan, setPlan] = useState<Record<string, unknown> | null>(null),
    [geojson, setGeojson] = useState<GeoJSON.FeatureCollection | null>(null),
    [mapError, setMapError] = useState(""),
    [removeTarget, setRemoveTarget] = useState<Resource | null>(null),
    [capabilities, setCapabilities] = useState<{
      operations: string[];
      planned_enabled: boolean;
    } | null>(null);
  const operationEnabled = Boolean(
    capabilities?.operations.includes(operation) &&
      (operation !== "planned" || capabilities.planned_enabled),
  );
  useEffect(() => {
    request<{ operations: string[]; planned_enabled: boolean }>("/capabilities")
      .then(setCapabilities)
      .catch((e) => setError(e.message));
    request<Resource[]>("/projects")
      .then(setProjects)
      .catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    let active = true;
    if (!project) return;
    request<Resource[]>("/projects/" + project + "/data-sources")
      .then((x) => {
        if (active) setDatasets(x);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [project]);
  useEffect(() => {
    if (tab === "history")
      request<Job[]>("/analysis-jobs")
        .then(setJobs)
        .catch((e) => setError(e.message));
  }, [tab]);
  useEffect(() => {
    if (!job || !["queued", "running"].includes(job.status)) return;
    const timer = setInterval(() => {
      request<Job>("/analysis-jobs/" + job.id)
        .then(setJob)
        .catch((e) => setError(e.message));
    }, 2000);
    return () => clearInterval(timer);
  }, [job]);
  useEffect(() => {
    let active = true;
    if (!selected.length) return;
    if (datasets.find((d) => d.id === selected[0])?.data.format === "geotiff")
      return;
    request<GeoJSON.FeatureCollection>(
      "/data-sources/" + encodeURIComponent(selected[0]) + "/content",
    )
      .then((x) => {
        if (active) {
          setGeojson(x);
          setMapError("");
        }
      })
      .catch((e) => {
        if (active) {
          setGeojson(null);
          setMapError(e.message);
        }
      });
    return () => {
      active = false;
    };
  }, [selected, datasets]);
  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await request<Resource>(
        "/projects",
        "POST",
        { name },
        me.csrf_token,
      );
      setProjects(await request<Resource[]>("/projects"));
      changeProject(r.id);
      setName("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function changeProject(id: string) {
    setProject(id);
    setSelected([]);
    setDatasets([]);
    setGeojson(null);
    setPlan(null);
    setJob(null);
  }
  async function upload(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("project_id", project);
      form.append("file", file);
      const raster = /\.tiff?$/i.test(file.name);
      const r = await request<Resource>(
        "/uploads/" + (raster ? "raster" : "vector"),
        "POST",
        form,
        me.csrf_token,
      );
      setDatasets(
        await request<Resource[]>("/projects/" + project + "/data-sources"),
      );
      setGeojson(null);
      setMapError("");
      setSelected([r.id]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function removeDataset() {
    if (!removeTarget) return;
    setBusy(true);
    setError("");
    try {
      await request(
        "/resources/" + encodeURIComponent(removeTarget.id),
        "DELETE",
        undefined,
        me.csrf_token,
      );
      setDatasets(datasets.filter((d) => d.id !== removeTarget.id));
      setSelected(selected.filter((id) => id !== removeTarget.id));
      setGeojson(null);
      setRemoveTarget(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function payload() {
    return {
      project_id: project,
      dataset_ids: selected,
      query,
      operation,
      distance_m: operation === "buffer" ? distance : null,
    };
  }
  async function preview() {
    setBusy(true);
    setError("");
    setPlan(null);
    try {
      setPlan(
        await request<Record<string, unknown>>(
          "/planner/intent",
          "POST",
          payload(),
          me.csrf_token,
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function analyze(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setJob(
        await request<Job>(
          "/analysis-jobs",
          "POST",
          { ...payload(), idempotency_key: crypto.randomUUID() },
          me.csrf_token,
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="work-tabs" role="tablist" aria-label="Workspace view">
        {["analysis", "data", "history"].map((x) => (
          <button
            key={x}
            role="tab"
            aria-selected={tab === x}
            onClick={() => setTab(x)}
          >
            {x === "data"
              ? "Data library"
              : x === "history"
                ? "Analysis history"
                : "Map & analysis"}
          </button>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="workspace-grid">
        <aside className="public-panel">
          <h2>Project data</h2>
          <label htmlFor="project">Current project</label>
          <select
            id="project"
            value={project}
            onChange={(e) => changeProject(e.target.value)}
          >
            <option value="">Choose a project</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.data.name}
              </option>
            ))}
          </select>
          <details>
            <summary>Create a project</summary>
            <form onSubmit={create}>
              <label htmlFor="project-name">New project name</label>
              <input
                id="project-name"
                required
                maxLength={100}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <button disabled={busy}>Create project</button>
            </form>
          </details>
          <hr />
          <label htmlFor="upload">Add private data</label>
          <input
            id="upload"
            type="file"
            accept=".geojson,.json,.csv,.gpkg,.zip,.tif,.tiff"
            disabled={!project || busy}
            onChange={(e) => {
              void upload(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <p className="small">
            GeoJSON first. CSV points, GeoPackage, zipped Shapefile and GeoTIFF
            require the corresponding server parser.
          </p>
          <h3>Layers</h3>
          {!datasets.length ? (
            <p className="small">
              {project
                ? "No datasets yet. Upload a file to begin."
                : "Choose or create a project."}
            </p>
          ) : (
            datasets.map((d) => (
              <label className="layer-choice" key={d.id}>
                <input
                  type="checkbox"
                  checked={selected.includes(d.id)}
                  onChange={(e) => {
                    setSelected(
                      e.target.checked
                        ? [...selected, d.id]
                        : selected.filter((id) => id !== d.id),
                    );
                    setPlan(null);
                    setGeojson(null);
                    setMapError("");
                  }}
                />
                <span>
                  {d.data.name}
                  <small>
                    {d.data.feature_count !== undefined
                      ? d.data.feature_count + " features"
                      : String(d.data.format || "Dataset")}
                  </small>
                </span>
              </label>
            ))
          )}
          <p className="small">
            Private to your account. The map shows the first selected readable
            layer.
          </p>
        </aside>
        <section>
          {tab === "history" ? (
            <section className="public-panel">
              <h2>Analysis history</h2>
              <p>Jobs visible to your account.</p>
              {!jobs.length ? (
                <p>No analysis jobs returned.</p>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Job</th>
                        <th>Status</th>
                        <th>Result</th>
                      </tr>
                    </thead>
                    <tbody>
                      {jobs.map((j) => (
                        <tr key={j.id}>
                          <td>{j.id}</td>
                          <td>{j.status}</td>
                          <td>
                            {j.status === "succeeded" ? (
                              <a href={"/results/" + j.id}>Open result</a>
                            ) : (
                              j.error_code || "—"
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : tab === "data" ? (
            <section className="public-panel">
              <h2>Private data library</h2>
              {removeTarget && (
                <section className="review-panel">
                  <h3>Remove {removeTarget.data.name}?</h3>
                  <p>
                    This removes the dataset from your active resources.
                    Existing retention policy applies.
                  </p>
                  <div className="actions">
                    <button
                      className="danger-button"
                      disabled={busy}
                      onClick={removeDataset}
                    >
                      Confirm removal
                    </button>
                    <button onClick={() => setRemoveTarget(null)}>
                      Keep dataset
                    </button>
                  </div>
                </section>
              )}
              {!datasets.length ? (
                <p>
                  Choose a project with datasets, or upload your first file.
                </p>
              ) : (
                datasets.map((d) => (
                  <section className="dataset-detail" key={d.id}>
                    <h3>{d.data.name}</h3>
                    <dl>
                      <div>
                        <dt>Format</dt>
                        <dd>{String(d.data.format || "GeoJSON")}</dd>
                      </div>
                      <div>
                        <dt>Features</dt>
                        <dd>{d.data.feature_count ?? "Not available"}</dd>
                      </div>
                      {["readable", "previewable", "analyzable"].map((k) => (
                        <div key={k}>
                          <dt>{k}</dt>
                          <dd>
                            {d.data[k] === undefined
                              ? "Not reported"
                              : d.data[k]
                                ? "Yes"
                                : "No"}
                          </dd>
                        </div>
                      ))}
                    </dl>
                    <a
                      href={
                        "/api/v1/data-sources/" +
                        encodeURIComponent(d.id) +
                        "/download"
                      }
                    >
                      Download original
                    </a>{" "}
                    <button
                      className="danger-button"
                      disabled={busy}
                      onClick={() => setRemoveTarget(d)}
                    >
                      Remove dataset
                    </button>
                    <details>
                      <summary>Inspect metadata</summary>
                      <pre>{JSON.stringify(d.data, null, 2)}</pre>
                    </details>
                  </section>
                ))
              )}
            </section>
          ) : (
            <>
              <section className="public-panel">
                <h2>What would you like to learn?</h2>
                <form onSubmit={analyze}>
                  <label htmlFor="query">Analysis request</label>
                  <textarea
                    id="query"
                    required
                    maxLength={4000}
                    value={query}
                    onChange={(e) => {
                      setQuery(e.target.value);
                      setPlan(null);
                    }}
                    placeholder="Measure each parcel and keep the result in this project."
                  />
                  <div className="analysis-controls">
                    <div>
                      <label htmlFor="operation">Operation</label>
                      <select
                        id="operation"
                        value={operation}
                        onChange={(e) => {
                          setOperation(e.target.value);
                          setPlan(null);
                        }}
                      >
                        {[
                          ["area_perimeter", "Area & perimeter"],
                          ["buffer", "Buffer"],
                          ["centroid", "Centroid"],
                          ["validate_geometry", "Validate geometry"],
                          ["planned", "Planned workflow (configured provider)"],
                        ].map(([value, label]) => (
                          <option
                            key={value}
                            value={value}
                            disabled={
                              !capabilities?.operations.includes(value) ||
                              (value === "planned" &&
                                !capabilities.planned_enabled)
                            }
                          >
                            {label}
                          </option>
                        ))}
                      </select>
                    </div>
                    {operation === "buffer" && (
                      <div>
                        <label htmlFor="distance">
                          Buffer distance (meters)
                        </label>
                        <input
                          id="distance"
                          type="number"
                          min="1"
                          max="100000"
                          value={distance}
                          onChange={(e) => setDistance(Number(e.target.value))}
                        />
                      </div>
                    )}
                  </div>
                  {!operationEnabled && (
                    <p role="status">
                      {!capabilities
                        ? "Loading available cloud operations…"
                        : operation === "planned" &&
                            !capabilities.planned_enabled
                          ? "Planned workflows require an enabled model provider. Choose an available deterministic operation."
                          : "This operation is disabled by service policy."}
                    </p>
                  )}
                  {operation === "planned" && selected.length > 0 && (
                    <div className="review-panel">
                      <strong>Input references for your query</strong>
                      {selected.map((id, i) => (
                        <p key={id}>
                          <code>layer_{i + 1}</code> —{" "}
                          {datasets.find((d) => d.id === id)?.data.name}
                        </p>
                      ))}
                    </div>
                  )}
                  <div className="actions">
                    <button
                      type="button"
                      disabled={
                        busy || !selected.length || !query || !operationEnabled
                      }
                      onClick={preview}
                    >
                      Review analysis plan
                    </button>
                    <button
                      disabled={
                        busy ||
                        !operationEnabled ||
                        !selected.length ||
                        (!["planned"].includes(operation) &&
                          selected.length !== 1)
                      }
                    >
                      {busy ? "Working…" : "Run analysis"}
                    </button>
                  </div>
                  {selected.length > 1 && operation !== "planned" && (
                    <p>
                      Choose one layer for this operation. Planned workflows can
                      use multiple layers when configured.
                    </p>
                  )}
                </form>
                {plan && (
                  <details open>
                    <summary>Plan preview</summary>
                    {plan.validation_only === true && (
                      <p>
                        This validates inputs and operation availability. It
                        does not execute or generate an analysis plan.
                      </p>
                    )}
                    <pre>{JSON.stringify(plan, null, 2)}</pre>
                  </details>
                )}
                {job && (
                  <section role="status" className="review-panel">
                    <strong>Job {job.status}</strong>
                    <p>{job.id}</p>
                    {job.status === "succeeded" && (
                      <a href={"/results/" + job.id}>View result and map →</a>
                    )}
                    {job.status === "failed" && (
                      <p>
                        Analysis did not complete. Error:{" "}
                        {job.error_code || "unavailable"}
                      </p>
                    )}
                  </section>
                )}
              </section>
              <section className="public-panel">
                <div className="maptitle">
                  <h2>Analysis map</h2>
                  <span className="badge">Private geometry view</span>
                </div>
                {datasets.find((d) => d.id === selected[0])?.data.format ===
                "geotiff" ? (
                  <RasterPreview
                    dataset={datasets.find((d) => d.id === selected[0])!}
                  />
                ) : geojson ? (
                  <DatasetMap geojson={geojson} />
                ) : (
                  <div className="map-empty">
                    <span aria-hidden="true">◈</span>
                    <h3>Your data belongs here.</h3>
                    <p>
                      Select a readable vector layer to inspect its geometry.
                    </p>
                  </div>
                )}
                {mapError &&
                  datasets.find((d) => d.id === selected[0])?.data.format !==
                    "geotiff" && <p role="alert">{mapError}</p>}
                <p className="small">
                  No external basemap requests are made. Download files for
                  independent inspection.
                </p>
                {geojson &&
                  datasets.find((d) => d.id === selected[0])?.data.format !==
                    "geotiff" && <FeatureTable geojson={geojson} />}
              </section>
            </>
          )}
        </section>
      </div>
    </>
  );
}
function DatasetMap({ geojson }: { geojson: GeoJSON.FeatureCollection }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const map = L.map(ref.current, { attributionControl: false });
    const layer = L.geoJSON(geojson, {
      style: { color: "#0a6e8a", weight: 2, fillOpacity: 0.2 },
      pointToLayer: (_, latlng) =>
        L.circleMarker(latlng, {
          radius: 6,
          color: "#0a6e8a",
          fillOpacity: 0.7,
        }),
    }).addTo(map);
    const bounds = layer.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.15), { maxZoom: 17 });
    else map.setView([0, 0], 2);
    return () => {
      map.remove();
    };
  }, [geojson]);
  return (
    <div
      ref={ref}
      className="result-map"
      role="region"
      aria-label="Selected dataset geometry map"
    />
  );
}
function FeatureTable({ geojson }: { geojson: GeoJSON.FeatureCollection }) {
  const features = geojson.features.slice(0, 100);
  const columns = [
    ...new Set(features.flatMap((f) => Object.keys(f.properties || {}))),
  ].slice(0, 8);
  return (
    <>
      <p className="small">
        Showing {features.length} of {geojson.features.length} features. Up to
        eight attribute columns.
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
  );
}

function RasterPreview({ dataset }: { dataset: Resource }) {
  return (
    <RasterMap
      key={dataset.id}
      url={
        "/api/v1/data-sources/" +
        encodeURIComponent(dataset.id) +
        "/preview.png"
      }
      bounds={dataset.data.bounds}
      name={dataset.data.name}
    />
  );
}
