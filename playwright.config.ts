import { defineConfig, devices } from '@playwright/test';

// RELEASE-MATH-V1 §4.2: mobil düzen testleri. Önce `npm run e2e:build` (sahte oturumlu statik derleme, apps/web/out-e2e), sonra
// `npm run test:e2e`. API çağrıları testte yakalanır; ağa çıkılmaz.
const port = Number(process.env.E2E_PORT ?? 4173);

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]] : 'list',
  use: { baseURL: `http://127.0.0.1:${port}`, trace: 'retain-on-failure', locale: 'tr-TR' },
  webServer: { command: 'node e2e/serve.mjs apps/web/out-e2e', url: `http://127.0.0.1:${port}/`, reuseExistingServer: !process.env.CI },
  // Derleme çıktısı denetimi (pwa.spec.ts) bir kez, kendi projesinde koşar; cihaz projeleri yalnız düzen testlerini alır.
  projects: [
    { name: 'pwa-build', testMatch: /pwa\.spec\.ts/, use: { ...devices['Desktop Chrome'] } },
    { name: 'iphone-se-375', testMatch: /mobile\.spec\.ts/, use: { ...devices['iPhone SE (3rd gen)'] } },
    { name: 'iphone-14-390', testMatch: /mobile\.spec\.ts/, use: { ...devices['iPhone 14'] } },
    { name: 'iphone-pro-max-430', testMatch: /mobile\.spec\.ts/, use: { ...devices['iPhone 14 Pro Max'] } },
    { name: 'android-360', testMatch: /mobile\.spec\.ts/, use: { ...devices['Galaxy S9+'], viewport: { width: 360, height: 760 } } },
    { name: 'narrow-320', testMatch: /mobile\.spec\.ts/, use: { ...devices['Galaxy S9+'], viewport: { width: 320, height: 640 } } },
    { name: 'iphone-landscape', testMatch: /mobile\.spec\.ts/, use: { ...devices['iPhone 14 landscape'] } },
    { name: 'desktop-1280', testMatch: /mobile\.spec\.ts/, use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 900 } } },
  ],
});
