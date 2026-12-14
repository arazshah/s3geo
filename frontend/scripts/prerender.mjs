import { createServer } from "vite";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

// Public content is present before JavaScript loads. React mounts the interactive
// product surface; authenticated and admin routes remain client applications.
const root = resolve(import.meta.dirname, "..");
const server = await createServer({ root, server: { middlewareMode: true } });
try {
  const pages = await server.ssrLoadModule("/src/public/ProductPages.tsx");
  const template = await readFile(resolve(root, "dist/index.html"), "utf8");
  const routes = [
    ["", pages.Landing],
    ["docs", pages.Guide],
    ["mcp", pages.Guide],
    ["developers", pages.Developers],
    ["capabilities", pages.Capabilities],
    ["use-cases", pages.UseCases],
  ];
  for (const [route, component] of routes) {
    const content = renderToStaticMarkup(createElement(component));
    const shell = `<div class="public-shell" dir="ltr"><header class="public-header"><a class="wordmark" href="/">S3Geo</a><nav aria-label="Main navigation"><a href="/">Product</a><a href="/capabilities">Capabilities</a><a href="/use-cases">Use cases</a><a href="/developers">Developers</a><a href="/docs">Docs</a><a href="https://live.s3geo.com/">Open workbench</a></nav></header><main class="public-main">${content}</main><footer class="public-footer">S3Geo · Smart Spatial System</footer></div>`;
    const directory = resolve(root, "dist", route);
    await mkdir(directory, { recursive: true });
    await writeFile(
      resolve(directory, "index.html"),
      template.replace(
        '<div id="root"></div>',
        `<div id="root">${shell}</div>`,
      ),
    );
  }
} finally {
  await server.close();
}
