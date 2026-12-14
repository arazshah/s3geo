import { lazy, Suspense, useEffect, useState } from "react";
import { request, type Me } from "./api";
import { Account, Result } from "./PrivateViews";
import {
  Landing,
  Capabilities,
  Developers,
  Guide,
  UseCases,
} from "./ProductPages";
import Workspace from "./Workspace";
import "./public.css";
const Admin = lazy(() => import("./Admin"));
export default function PublicApp() {
  const [me, setMe] = useState<Me | null>(null),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [menu, setMenu] = useState(false),
    [site, setSite] = useState<{
      announcement: string;
      maintenance_notice: string;
    } | null>(null);
  const path = window.location.pathname;
  const live = window.location.hostname === "live.s3geo.com";
  const privatePage =
    path === "/account" ||
    path === "/workspace" ||
    path.startsWith("/results/") ||
    live;
  useEffect(() => {
    let active = true;
    document.documentElement.lang = "en";
    document.documentElement.dir = "ltr";
    document.title = "S3Geo — Spatial questions. Traceable answers.";
    request<{ announcement: string; maintenance_notice: string }>("/site")
      .then((x) => {
        if (active) setSite(x);
      })
      .catch(() => {});
    request<Me>("/auth/me")
      .then((x) => {
        if (active) setMe(x);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);
  async function logout() {
    try {
      await request("/auth/logout", "POST", {}, me?.csrf_token);
      setMe(null);
      window.location.assign("/");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <div className="public-shell" dir="ltr">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="public-header">
        <a className="wordmark" href="/" aria-label="S3Geo home">
          <span className="brand-icon" aria-hidden="true">
            ◈
          </span>
          S3Geo
        </a>
        <button
          className="menu-toggle"
          aria-expanded={menu}
          aria-controls="main-nav"
          onClick={() => setMenu(!menu)}
        >
          Menu
        </button>
        <nav
          id="main-nav"
          className={menu ? "open" : ""}
          aria-label="Main navigation"
        >
          <a href="/">Product</a>
          <a href="/capabilities">Capabilities</a>
          <a href="/use-cases">Use cases</a>
          <a href="/developers">Developers</a>
          <a href="/docs">Docs</a>
          <span className="nav-spacer" />
          {me ? (
            <>
              <a href="/account">Account</a>
              <button className="text-button" onClick={logout}>
                Sign out
              </button>
            </>
          ) : (
            <a href="/api/v1/auth/login?return_to=/account">Sign in</a>
          )}
          <a className="primary-link" href="https://live.s3geo.com/">
            Open workbench ↗
          </a>
        </nav>
      </header>
      {site?.announcement && (
        <p className="site-notice" role="status">
          {site.announcement}
        </p>
      )}
      {site?.maintenance_notice && (
        <p className="site-notice maintenance" role="status">
          {site.maintenance_notice}
        </p>
      )}
      <main
        id="main"
        className={
          "public-main " +
          (privatePage || path.startsWith("/admin") ? "app-main" : "")
        }
      >
        {error && <p role="alert">{error}</p>}
        {path.startsWith("/admin") ? (
          <Suspense fallback={<p role="status">Loading administration…</p>}>
            <Admin me={me} loading={loading} />
          </Suspense>
        ) : privatePage ? (
          <>
            <div className="page-heading">
              <p className="eyebrow">S3GEO / PRIVATE WORKSPACE</p>
              <h1>
                {path === "/account"
                  ? "Account & connections"
                  : path.startsWith("/results/")
                    ? "Analysis result"
                    : "Your spatial workbench"}
              </h1>
            </div>
            {loading ? (
              <p role="status">Loading your workspace…</p>
            ) : !me ? (
              <Login />
            ) : path === "/account" ? (
              <Account me={me} />
            ) : path.startsWith("/results/") ? (
              <Result jobId={path.split("/")[2]} />
            ) : (
              <Workspace me={me} />
            )}
          </>
        ) : path === "/capabilities" ? (
          <Capabilities />
        ) : path === "/developers" ? (
          <Developers />
        ) : path === "/docs" ||
          path === "/mcp" ||
          window.location.hostname === "mcp.s3geo.com" ? (
          <Guide />
        ) : path === "/use-cases" ? (
          <UseCases />
        ) : (
          <Landing />
        )}
      </main>
      <footer className="public-footer">
        <a className="wordmark" href="/">
          S3Geo
        </a>
        <span>Smart Spatial System. Connected to your work.</span>
        <a href="/mcp">MCP integration</a>
        <a href="/docs">Documentation</a>
        <a href="/admin">Administration</a>
      </footer>
    </div>
  );
}
export function Login() {
  return (
    <section className="public-panel login-panel">
      <h2>Sign in to your private workspace.</h2>
      <p>
        Manage projects, upload your data and keep your analysis results in one
        place.
      </p>
      <a
        className="primary-link"
        href={
          "/api/v1/auth/login?return_to=" +
          encodeURIComponent(window.location.pathname)
        }
      >
        Sign in to S3Geo
      </a>
    </section>
  );
}
