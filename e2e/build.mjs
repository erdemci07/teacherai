// RELEASE-MATH-V1 §4.2: Playwright derlemesi. Sahte oturum ve sahte API adresi yalnız burada verilir. Çıktı yayın klasörü
// apps/web/out'ta bırakılmaz: apps/web/out-e2e'ye taşınır (Hosting yalnız apps/web/out'u yayımlar). Hosting öncesi
// apps/web/scripts/check-release-build.mjs test derlemesini ayrıca reddeder.
import { spawnSync } from 'node:child_process';
import { existsSync, renameSync, rmSync } from 'node:fs';

const env = { ...process.env, NEXT_PUBLIC_E2E_AUTH: 'fake', NEXT_PUBLIC_API_BASE_URL: 'https://api.e2e.test/api/v1' };
for (const key of Object.keys(env)) if (key.startsWith('NEXT_PUBLIC_FIREBASE_')) delete env[key];
const result = spawnSync('npm', ['run', 'build:web'], { env, stdio: 'inherit', shell: process.platform === 'win32' });
if (result.status !== 0) process.exit(result.status ?? 1);
rmSync('apps/web/out-e2e', { recursive: true, force: true });
renameSync('apps/web/out', 'apps/web/out-e2e');
if (existsSync('apps/web/out')) process.exit(1);
console.log('e2e derlemesi: apps/web/out-e2e (yayın klasörü apps/web/out boş bırakıldı)');
