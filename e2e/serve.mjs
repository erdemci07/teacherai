// RELEASE-MATH-V1 §4.2: apps/web/out statik dışa aktarımını Firebase Hosting gibi sunar (cleanUrls, dizin index.html).
import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { extname, join, normalize, resolve, sep } from 'node:path';

const root = resolve(process.argv[2] ?? 'apps/web/out');
const port = Number(process.env.E2E_PORT ?? 4173);
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
  '.woff2': 'font/woff2', '.txt': 'text/plain',
};

async function file(path) {
  try {
    return (await stat(path)).isFile() ? path : null;
  } catch {
    return null;
  }
}

createServer(async (request, response) => {
  const url = new URL(request.url ?? '/', 'http://localhost');
  const relative = normalize(decodeURIComponent(url.pathname)).split(sep).filter(Boolean).join(sep);
  const base = join(root, relative);
  if (base !== root && !base.startsWith(root + sep)) {
    response.writeHead(403).end();
    return;
  }
  const found = (await file(base)) ?? (await file(join(base, 'index.html'))) ?? (await file(`${base}.html`));
  if (!found) {
    const page = await readFile(join(root, '404.html')).catch(() => 'yok');
    response.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8' }).end(page);
    return;
  }
  response.writeHead(200, { 'Content-Type': types[extname(found)] ?? 'application/octet-stream' }).end(await readFile(found));
}).listen(port, '127.0.0.1', () => console.log(`e2e sunucu http://127.0.0.1:${port}`));
