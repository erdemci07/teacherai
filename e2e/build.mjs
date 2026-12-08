// RELEASE-MATH-V1 §4.2: Playwright derlemesi. Sahte oturum ve sahte API adresi yalnız burada verilir; production
// derlemesi (deploy_plan) NEXT_PUBLIC_E2E_AUTH tanımlıysa durur.
import { spawnSync } from 'node:child_process';

const env = { ...process.env, NEXT_PUBLIC_E2E_AUTH: 'fake', NEXT_PUBLIC_API_BASE_URL: 'https://api.e2e.test/api/v1' };
for (const key of Object.keys(env)) if (key.startsWith('NEXT_PUBLIC_FIREBASE_')) delete env[key];
const result = spawnSync('npm', ['run', 'build:web'], { env, stdio: 'inherit', shell: process.platform === 'win32' });
process.exit(result.status ?? 1);
