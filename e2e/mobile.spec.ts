import { expect, test, type Page } from '@playwright/test';
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

// RELEASE-MATH-V1 §4.2: çözüm ve etkileşim akışı mobil ekranlarda. API yakalanır ve fikstürle yanıtlanır
// (scripts/build_e2e_fixtures.py); sağlayıcı veya ağ çağrısı yoktur.
const api = JSON.parse(readFileSync(join('e2e', 'fixtures', 'api.json'), 'utf-8'));
const IMAGE = join('evals', 'datasets', 'smoke', 'linear-single.png');
const API = 'https://api.e2e.test/api/v1';
const ACTIONS = [
  { key: 'simplify', label: 'Daha basit anlat' },
  { key: 'alternative', label: 'Başka yöntem göster' },
  { key: 'hint', label: 'İpucu ver' },
  { key: 'similar_example', label: 'Benzer örnek göster' },
] as const;

function ok(data: unknown) {
  return { status: 200, contentType: 'application/json', body: JSON.stringify({ success: true, data }) };
}

async function mockApi(page: Page, unknown: string[]) {
  await page.route(`${API}/**`, async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace('/api/v1', '');
    if (path === '/vision/analyze') return route.fulfill(ok(api.analysis));
    if (path === '/lessons/generate') return route.fulfill(ok(api.lesson));
    const interact = path.match(/^\/lessons\/[^/]+\/interact$/);
    if (interact) return route.fulfill(ok(api.interactions[route.request().postDataJSON().action] ?? api.interactions.simplify));
    if (/^\/lessons\/[^/]+\/practice\/[^/]+\/answer$/.test(path)) return route.fulfill(ok(api.practice_feedback));
    unknown.push(`${route.request().method()} ${path}`);
    return route.fulfill(ok(null));
  });
}

function watchConsole(page: Page) {
  const errors: string[] = [];
  // WebKit, Android klavyesi için bilerek konan (TA-006) `interactive-widget` görünüm anahtarını tanımadığını yazar;
  // uygulama hatası değildir ve yalnız bu ileti hariç tutulur.
  const ignored = /^Viewport argument key "interactive-widget" not recognized and ignored\.$/;
  page.on('console', (message) => { if (message.type() === 'error' && !ignored.test(message.text())) errors.push(message.text()); });
  page.on('pageerror', (error) => errors.push(error.message));
  return errors;
}

async function solve(page: Page) {
  await page.goto('/solve/');
  await page.locator('input[type="file"]').first().setInputFiles(IMAGE);
  await page.getByRole('button', { name: /Soruyu Çöz/ }).click();
  await expect(page.getByText('Nasıl, burası oturdu mu?')).toBeVisible({ timeout: 30_000 });
}

async function noPageOverflow(page: Page) {
  const { scroll, client } = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
  expect(scroll, 'sayfa düzeyinde yatay taşma').toBeLessThanOrEqual(client + 1);
}

/** Kaydırılabilir bir kutunun içinde olmayan hiçbir öğe görünür alanın sağından taşmaz (kesilen içerik yok). */
async function noClippedContent(page: Page, selector: string) {
  const clipped = await page.evaluate((root) => {
    const width = document.documentElement.clientWidth;
    const scrollable = (el: Element | null): boolean => {
      for (let node = el; node && node !== document.body; node = node.parentElement) {
        const style = getComputedStyle(node);
        if (['auto', 'scroll'].includes(style.overflowX) && node.scrollWidth > node.clientWidth) return true;
      }
      return false;
    };
    const out: string[] = [];
    for (const el of document.querySelectorAll(`${root} *`)) {
      // KaTeX kök/ok işaretleri çok geniş SVG'yi kendi .hide-tail kutusunda bilerek kırpar; içerik kesilmesi değildir.
      if (el.closest('.katex svg, .katex .hide-tail, .katex-mathml')) continue;  // MathML: ekran okuyucu kopyası, kırpılmış
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      if (rect.right > width + 1 && !scrollable(el)) out.push(`${el.tagName}.${el.className} right=${Math.round(rect.right)}`);
    }
    return out.slice(0, 5);
  }, selector);
  expect(clipped, 'kutu dışında kesilen içerik').toEqual([]);
}

async function verticalFlow(page: Page) {
  const boxes = await page.locator('.adaptiveResponse > *').evaluateAll((els) =>
    els.map((el) => { const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, tag: el.tagName }; }));
  expect(boxes.length).toBeGreaterThan(1);
  for (let i = 1; i < boxes.length; i += 1) {
    expect(boxes[i]!.top, `${boxes[i]!.tag} bir öncekinin altında`).toBeGreaterThanOrEqual(boxes[i - 1]!.bottom - 1);
  }
}

async function touchTargets(page: Page) {
  const small = await page.locator('main button:visible, main input:not([type="file"]):visible, main a[href]:visible').evaluateAll((els) =>
    els.map((el) => { const r = el.getBoundingClientRect(); return { name: (el.textContent || el.getAttribute('aria-label') || el.tagName).trim().slice(0, 30), w: r.width, h: r.height }; })
      .filter((box) => box.w < 44 || box.h < 44));
  expect(small, 'dokunma hedefi 44×44 pikselden küçük').toEqual([]);
}

async function inputFontSize(page: Page) {
  const sizes = await page.locator('main input:not([type="file"]):visible, main textarea:visible').evaluateAll((els) =>
    els.map((el) => parseFloat(getComputedStyle(el).fontSize)));
  for (const size of sizes) expect(size, 'giriş alanı yazısı (iOS yakınlaştırması)').toBeGreaterThanOrEqual(16);
}

async function safeArea(page: Page) {
  const missing = await page.evaluate(() => {
    const out: string[] = [];
    for (const el of document.querySelectorAll('body *')) {
      const style = getComputedStyle(el);
      if (!['fixed', 'sticky'].includes(style.position) || style.bottom !== '0px') continue;
      const rect = el.getBoundingClientRect();
      // Yalnız ekranın altına yapışan çubuklar (tam yükseklikteki yan ray değil).
      if (rect.height === 0 || rect.height > window.innerHeight / 2) continue;
      const classes = [...el.classList];
      const covered = [...document.styleSheets].some((sheet) => {
        try {
          return [...sheet.cssRules].some((rule) => /safe-area-inset-bottom|--ta-safe-bottom/.test(rule.cssText)
            && classes.some((name) => rule.cssText.includes(`.${name}`)));
        } catch { return false; }
      });
      if (!covered) out.push(classes.join('.') || el.tagName);
    }
    return out;
  });
  expect(missing, 'alt sabit çubuk safe-area-inset-bottom kullanmalı').toEqual([]);
}

async function shot(page: Page, name: string, project: string) {
  const phase = process.env.UI_SHOTS;
  if (!phase) return;
  const dir = join('docs', 'ui', 'release-math-v1');
  mkdirSync(dir, { recursive: true });
  await page.screenshot({ path: join(dir, `${phase}-${name}-${project}.png`), fullPage: false });
}

test('çözüm ve dört etkileşim mobilde alt alta, kesilmeden ve kaydırılabilir görünür', async ({ page }, info) => {
  const unknown: string[] = [];
  const errors = watchConsole(page);
  await mockApi(page, unknown);
  await solve(page);
  await noPageOverflow(page);
  await noClippedContent(page, '.solutionMobileScreen, .teacherBoard');
  await safeArea(page);
  for (const action of ACTIONS) {
    await page.getByRole('button', { name: new RegExp(action.label) }).click();
    const response = page.locator('.adaptiveResponse');
    await expect(response).toBeVisible();
    await expect(response.locator('h4')).toBeVisible();
    if (action.key === 'simplify') {
      await page.locator('.postSolution').scrollIntoViewIfNeeded();
      await shot(page, 'simplify', info.project.name);
    }
    await verticalFlow(page);
    await noPageOverflow(page);
    await noClippedContent(page, '.afterSolutionActions');
    const last = response.locator(':scope > *').last();
    await last.scrollIntoViewIfNeeded();
    await expect(last).toBeInViewport();
  }
  // Pratik sorusu: giriş alanı ve kontrol düğmesi
  await inputFontSize(page);
  await page.locator('.adaptiveResponse input').fill('4');
  await page.getByRole('button', { name: 'Kontrol et' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'doğru' })).toBeVisible();
  await touchTargets(page);
  await noPageOverflow(page);
  expect(errors, 'konsolda hata').toEqual([]);
  expect(unknown.filter((path) => !/^GET \/(curriculum|students?|topics)/.test(path)), 'beklenmeyen API çağrısı').toEqual([]);
});

test('çözüm tahtası uzun ifadeleri kendi kutusunda kaydırır', async ({ page }, info) => {
  const unknown: string[] = [];
  await mockApi(page, unknown);
  await solve(page);
  await page.locator('.teacherBoard').first().scrollIntoViewIfNeeded();
  await shot(page, 'board', info.project.name);
  await noPageOverflow(page);
  await noClippedContent(page, '.teacherBoard');
});
