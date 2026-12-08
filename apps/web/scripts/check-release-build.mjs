// RELEASE-MATH-V1: Hosting yayınından önce (firebase.json predeploy) apps/web/out'un gerçek bir production derlemesi
// olduğunu denetler. Playwright test derlemesi (sahte oturum, api.e2e.test) veya yerel API adresi canlıya gidemez.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const out = join(process.cwd(), 'apps', 'web', 'out');
const fail = (message) => { console.error(`YAYIN DURDURULDU: ${message}`); process.exit(1); };
if (!existsSync(join(out, 'index.html'))) fail('apps/web/out/index.html yok; önce deploy_plan ile production derlemesi yapın.');

const files = [];
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path);
    else if (name.endsWith('.js')) files.push(path);
  }
};
walk(join(out, '_next', 'static'));
const text = files.map((file) => readFileSync(file, 'utf-8')).join('\n');
for (const marker of ['api.e2e.test', 'localhost:8000/api/v1', '127.0.0.1:8000/api/v1']) {
  if (text.includes(marker)) fail(`derlemede "${marker}" var (test veya yerel derleme).`);
}
const apis = [...new Set(text.match(/https:\/\/[a-z0-9.-]+\.run\.app\/api\/v1/g) ?? [])];
if (apis.length !== 1) fail(`derlemede tek bir Cloud Run API adresi bekleniyordu, bulunan: ${apis.join(', ') || 'yok'}.`);
if (!/apiKey:"AIza[0-9A-Za-z_-]{35}"/.test(text) && !text.includes('AIza')) fail('Firebase web yapılandırması derlemede yok (giriş çalışmaz).');
console.log(`Yayın denetimi geçti: API ${apis[0]}`);
