import { useEffect, useState } from "react";
import { request } from "./api";
export const ENDPOINT = "https://mcp.s3geo.com/mcp";
export function SpatialIllustration() {
  return (
    <div className="mapcard">
      <div className="maptitle">
        <span>From spatial question to evidence</span>
        <span className="badge">Illustrative workflow</span>
      </div>
      <svg
        className="spatial-art"
        viewBox="0 0 640 430"
        role="img"
        aria-label="Schematic map of sites connected by roads alongside a river"
      >
        <defs>
          <pattern
            id="grid"
            width="40"
            height="40"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M40 0H0V40"
              fill="none"
              stroke="#c5d6d6"
              strokeWidth=".6"
            />
          </pattern>
        </defs>
        <rect width="640" height="430" fill="#e6eeea" />
        <rect width="640" height="430" fill="url(#grid)" />
        <path
          d="M380 -30C230 70 500 130 340 240S310 350 220 460"
          fill="none"
          stroke="#bed9e1"
          strokeWidth="60"
        />
        <g fill="#d3dfd1" stroke="#adbfaf">
          <path d="M40 30L210 45 185 155 45 120Z" />
          <path d="M420 245L590 210 610 385 420 375Z" />
          <path d="M65 260L195 235 220 360 35 370Z" />
        </g>
        <g stroke="#fff" strokeWidth="13" fill="none">
          <path d="M-10 190L660 120M130 -20L270 450M-10 340L650 280M470 -10L530 450" />
        </g>
        <g stroke="#bdc8c1" strokeWidth="2" fill="none">
          <path d="M-10 190L660 120M130 -20L270 450M-10 340L650 280M470 -10L530 450" />
        </g>
        <circle
          cx="265"
          cy="195"
          r="85"
          fill="#0a6e8a"
          fillOpacity=".09"
          stroke="#0a6e8a"
          strokeDasharray="5 5"
        />
        <g fill="#0a6e8a" stroke="white" strokeWidth="4">
          <circle cx="210" cy="160" r="8" />
          <circle cx="345" cy="152" r="8" />
          <circle cx="285" cy="282" r="8" />
          <circle cx="455" cy="290" r="8" />
        </g>
        <path
          d="M242 181L276 171 288 204 253 216Z"
          fill="#b56b38"
          stroke="white"
          strokeWidth="3"
        />
        <rect x="385" y="33" width="220" height="82" rx="6" fill="white" />
        <text x="402" y="61" fill="#526a76" fontSize="12">
          THE ANALYSIS PATH
        </text>
        <text x="402" y="88" fill="#142f3b" fontSize="15">
          Input → plan → result
        </text>
        <text x="22" y="405" fill="#526a76" fontSize="12">
          Schematic geography · no analysis executed
        </text>
      </svg>
      <div className="resultline">
        <strong>See the map. Inspect the reasoning.</strong>
        <p>Keep source data, execution and outputs together.</p>
      </div>
    </div>
  );
}
export function Landing() {
  return (
    <>
      <section className="public-hero">
        <div>
          <p className="eyebrow">SMART SPATIAL SYSTEM</p>
          <h1>
            Ask a spatial question.
            <br />
            <em>Follow every step.</em>
          </h1>
          <p className="lead">
            Turn geographic data into useful answers. A private workbench, a
            Python engine and an MCP connection—with the evidence behind every
            result.
          </p>
          <div className="actions">
            <a className="primary-link" href="https://live.s3geo.com/">
              Open workbench <span aria-hidden="true">↗</span>
            </a>
            <a className="secondary-link" href="/developers">
              Use Python
            </a>
          </div>
          <p className="small">
            Your data. Your projects. A traceable analysis.
          </p>
        </div>
        <SpatialIllustration />
      </section>
      <div className="workflow">
        <div>
          <b>01 / Bring your data</b>
          <p>Private project datasets</p>
        </div>
        <div>
          <b>02 / Review your analysis</b>
          <p>Explicit inputs and operations</p>
        </div>
        <div>
          <b>03 / Explore the evidence</b>
          <p>Maps, results and downloadable files</p>
        </div>
      </div>
      <section className="split-section">
        <article>
          <p className="eyebrow">ONE ENGINE, THREE WAYS IN</p>
          <h2>Work where your questions begin.</h2>
          <p>
            Explore data in the browser, integrate Smart Spatial System in
            Python, or connect an assistant to your authorized S3Geo resources.
          </p>
          <a href="/capabilities">Explore capabilities →</a>
        </article>
        <div className="channel-list">
          <a href="https://live.s3geo.com/">
            <strong>Live workbench</strong>
            <span>Projects, data, maps and analysis ↗</span>
          </a>
          <a href="/developers">
            <strong>Python package</strong>
            <span>Your environment and workflows ↗</span>
          </a>
          <a href="/mcp">
            <strong>MCP integration</strong>
            <span>Your assistant, connected to your data ↗</span>
          </a>
        </div>
      </section>
      <section className="public-section dark-panel">
        <p className="eyebrow">SPATIAL WORK, MADE EXPLICIT</p>
        <h2>Useful answers start with accountable inputs.</h2>
        <p>
          Choose your dataset and operation. Inspect output geometry and
          preserve the original files. S3Geo keeps analysis resources scoped to
          your account.
        </p>
        <a className="secondary-link" href="/docs">
          Read the documentation
        </a>
      </section>
    </>
  );
}
export function Capabilities() {
  const [data, setData] = useState<{
      core_version: string;
      capabilities: { name: string; description: string }[];
      planned_enabled?: boolean;
    } | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    request<typeof data>("/capabilities")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <article className="public-prose">
      <p className="eyebrow">CAPABILITY CATALOG</p>
      <h1>Know what your analysis can do.</h1>
      <p className="lead">
        The cloud service exposes a bounded set of operations from the pinned
        Smart Spatial System engine.
      </p>
      {error && <p role="alert">{error}</p>}
      {data ? (
        <>
          <p>
            Core version: <code>{data.core_version}</code>
          </p>
          <div className="feature-grid">
            {data.capabilities.map((c) => (
              <section className="public-panel" key={c.name}>
                <h2>{c.name.replaceAll("_", " ")}</h2>
                <p>{c.description}</p>
              </section>
            ))}
          </div>
          <p>
            Planned workflows:{" "}
            {data.planned_enabled
              ? "configured"
              : "require provider configuration"}
            . Installed source capabilities do not imply that every optional
            dependency or cloud connector is enabled.
          </p>
        </>
      ) : (
        !error && <p role="status">Loading capability catalog…</p>
      )}
      <a href="https://live.s3geo.com/" className="primary-link">
        Open workbench
      </a>
    </article>
  );
}
export function Developers() {
  return (
    <article className="public-prose">
      <p className="eyebrow">DEVELOPERS / PYTHON</p>
      <h1>A Python engine at the center.</h1>
      <p className="lead">
        Smart Spatial System is the upstream analysis engine. S3Geo adds private
        projects, managed execution and shared browser/MCP resources.
      </p>
      <h2>Start with the authoritative package</h2>
      <p>
        Follow the upstream installation and provider configuration instructions
        for the version you use.
      </p>
      <a href="https://github.com/arazshah/smart_spatial_system">
        Smart Spatial System source & documentation ↗
      </a>
      <pre>
        {
          'import s3geo\n\n# Configure your provider and prepare your layers first.\nresult = s3geo.query(\n    "Compare access to transit for these sites",\n    layers={"sites": sites, "transit": transit},\n)'
        }
      </pre>
      <p className="small">
        Conceptual package example. Requires prepared layers, optional
        dependencies and a configured model provider. Cloud operations have a
        separate capability policy.
      </p>
      <h2>Prefer a managed connection?</h2>
      <p>
        Use MCP to work with your existing private cloud projects and persistent
        results.
      </p>
      <a href="/mcp">Connect an assistant →</a>
    </article>
  );
}
export function Guide() {
  const [message, setMessage] = useState("");
  return (
    <article className="public-prose">
      <p className="eyebrow">DOCUMENTATION / MCP</p>
      <h1>Your assistant, spatially connected.</h1>
      <p className="lead">
        Connect an MCP client to the same authorized projects, datasets and
        results you use in the workbench.
      </p>
      <label htmlFor="endpoint">Streamable HTTP endpoint</label>
      <div className="inline-form">
        <input id="endpoint" readOnly value={ENDPOINT} />
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(ENDPOINT);
              setMessage("Endpoint copied.");
            } catch {
              setMessage("Select and copy the endpoint manually.");
            }
          }}
        >
          Copy endpoint
        </button>
      </div>
      <p role="status">{message}</p>
      <h2>Claude Code</h2>
      <pre>
        claude mcp add --transport http --client-id s3geo-mcp s3geo {ENDPOINT}
      </pre>
      <p>
        Run <code>/mcp</code> and complete browser sign in. The registered
        client ID is <code>s3geo-mcp</code>; open client registration is
        disabled.
      </p>
      <h2>Other clients</h2>
      <p>
        Choose a remote Streamable HTTP server. OAuth support depends on your
        client. For clients that support authorization headers, create a scoped
        personal token and supply it as a Bearer token.
      </p>
      <h2>Available tools</h2>
      <div className="tool-list">
        {[
          "list_projects",
          "list_datasets",
          "describe_dataset",
          "preview_analysis",
          "run_analysis",
          "get_analysis_status",
          "get_analysis_results",
        ].map((x) => (
          <code key={x}>{x}</code>
        ))}
      </div>
      <h2>Data and execution</h2>
      <p>
        Start with WGS84 GeoJSON. Additional format support depends on installed
        parsers. Inspect the workbench capability catalog before choosing an
        operation. Metric vector measurements use a local projected CRS; data
        spanning multiple zones needs careful review.
      </p>
      <h2>Using the workbench</h2>
      <p>
        Sign in, create a project, and upload a vector or raster dataset. Check
        its validation status and preview before selecting it for analysis.
        Results remain attached to your account and project. Download available
        outputs from the result view, and return to project history to inspect
        earlier requests.
      </p>
      <p>
        The capability catalog shows which operations are currently enabled.
        Planning depends on the configured model provider and execution policy.
        Administrators can manage access, quotas, model credentials, email,
        storage, jobs, and audit records in the administration panel.
      </p>
      <p>
        OAuth access tokens expire within five minutes. Personal tokens are
        limited to your analysis resources and cannot access administration.
      </p>
      <a className="primary-link" href="/account">
        Manage personal tokens
      </a>
    </article>
  );
}
export function UseCases() {
  return (
    <article className="public-prose">
      <p className="eyebrow">USE CASES</p>
      <h1>Questions grounded in geography.</h1>
      <p className="lead">
        Start with a precise operation. Build toward richer workflows as the
        required capabilities become available.
      </p>
      <div className="feature-grid">
        {[
          [
            "Land & parcels",
            "Measure polygon area and perimeter. Check input geometry before using it downstream.",
          ],
          [
            "Proximity & coverage",
            "Build distance buffers around features and inspect their output geometry.",
          ],
          [
            "Dataset preparation",
            "Validate geometry or derive centroids before the next stage of your workflow.",
          ],
        ].map(([title, text]) => (
          <section className="public-panel" key={title}>
            <h2>{title}</h2>
            <p>{text}</p>
          </section>
        ))}
      </div>
      <p>
        These are workflow examples, not verified customer case studies. Complex
        routing, raster and multi-step workflows depend on configured runtime
        capabilities.
      </p>
      <a href="https://live.s3geo.com/" className="primary-link">
        Start a project
      </a>
    </article>
  );
}
