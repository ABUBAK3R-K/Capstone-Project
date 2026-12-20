import http from "node:http";
import { createReadStream, statSync } from "node:fs";
import { extname } from "node:path";
import { pathToFileURL } from "node:url";
const types = {
  ".png": "image/png",
  ".pdf": "application/pdf",
  ".apk": "application/vnd.android.package-archive",
  ".html": "text/html; charset=utf-8",
  ".json": "application/json",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
  ".ttf": "font/ttf",
  ".txt": "text/plain; charset=utf-8",
};
export const server = http.createServer((req, res) => {
  if (!["GET", "HEAD"].includes(req.method)) return res.writeHead(405).end();
  const url = new URL(req.url, "http://localhost").pathname;
  const path = url + (url.endsWith("/") ? "index.html" : "");
  if (
    !/^\/(?:download\/|privacy\/)?[a-zA-Z0-9_.-]+$/.test(path) ||
    !types[extname(path)]
  )
    return res.writeHead(404).end();
  const file = new URL("../website" + path, import.meta.url);
  const stat = statSync(file, { throwIfNoEntry: false });
  if (!stat?.isFile()) return res.writeHead(404).end();
  res.setHeader("Content-Type", types[extname(path)]);
  res.setHeader("Content-Length", stat.size);
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
  );
  if (path.endsWith(".apk"))
    res.setHeader(
      "Content-Disposition",
      'attachment; filename="' + path.slice(1) + '"',
    );
  if (req.method === "HEAD") return res.end();
  createReadStream(file)
    .on("error", () => res.destroy())
    .pipe(res);
});
if (import.meta.url === pathToFileURL(process.argv[1]).href)
  server.listen(4173, "127.0.0.1", () =>
    console.log("CityGuide website at http://127.0.0.1:4173"),
  );
