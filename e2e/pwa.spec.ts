import { expect, test } from '@playwright/test';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

// RELEASE-MATH-V1 §5: derlenmiş statik çıktıda manifest, Safari bağlantı etiketleri ve simgeler.
const OUT = join('apps', 'web', 'out-e2e');

test.describe('PWA ve Safari simgeleri', () => {
  test('manifest geçerli ve simgeleri gösteriyor', async ({ request }) => {
    const response = await request.get('/manifest.webmanifest');
    expect(response.ok()).toBe(true);
    const manifest = await response.json();
    expect(manifest).toMatchObject({ name: 'TeacherAI', short_name: 'TeacherAI', lang: 'tr', start_url: '/', scope: '/', display: 'standalone' });
    const sizes = manifest.icons.map((icon: { sizes: string; purpose?: string }) => `${icon.sizes}:${icon.purpose ?? 'any'}`);
    expect(sizes).toEqual(expect.arrayContaining(['192x192:any', '512x512:any', '512x512:maskable']));
    for (const icon of manifest.icons) expect(existsSync(join(OUT, icon.src))).toBe(true);
  });

  test('index.html apple-touch-icon, manifest ve apple-web-app etiketlerini taşır', async () => {
    const html = readFileSync(join(OUT, 'index.html'), 'utf-8');
    expect(html).toMatch(/<link rel="apple-touch-icon" href="\/apple-icon\.png[^"]*"[^>]*sizes="180x180"/);
    expect(html).toMatch(/<link rel="manifest" href="\/manifest\.webmanifest"/);
    expect(html).toContain('name="apple-mobile-web-app-title" content="TeacherAI"');
    expect(html).toMatch(/name="(apple-)?mobile-web-app-capable" content="yes"/);
    expect(html).toMatch(/<link rel="icon" href="\/favicon\.ico/);
    for (const file of ['apple-icon.png', 'icon.png', 'favicon.ico']) expect(existsSync(join(OUT, file))).toBe(true);
  });

  test('180×180 apple simgesi opak (iOS saydamlığı siyaha çevirir)', async ({ page }) => {
    await page.goto('/');
    const result = await page.evaluate(async () => {
      const image = new Image();
      image.src = '/apple-icon.png';
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = image.naturalWidth; canvas.height = image.naturalHeight;
      const context = canvas.getContext('2d')!;
      context.drawImage(image, 0, 0);
      const data = context.getImageData(0, 0, canvas.width, canvas.height).data;
      let transparent = 0;
      for (let i = 3; i < data.length; i += 4) if (data[i]! < 255) transparent += 1;
      return { width: image.naturalWidth, height: image.naturalHeight, transparent };
    });
    expect(result).toEqual({ width: 180, height: 180, transparent: 0 });
  });
});
