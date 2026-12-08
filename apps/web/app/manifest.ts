import type { MetadataRoute } from 'next';

// RELEASE-MATH-V1 §5: ana ekrana ekleme. Service worker yoktur (önbellek bayatlığı riski istenmiyor).
export const dynamic = 'force-static';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'TeacherAI',
    short_name: 'TeacherAI',
    description: 'Matematiği mantığıyla, öğretmen gibi adım adım öğren.',
    lang: 'tr',
    start_url: '/',
    scope: '/',
    display: 'standalone',
    background_color: '#f6f1e7',
    theme_color: '#f6f1e7',
    icons: [
      { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
      { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
  };
}
