// RELEASE-MATH-V1: statik dışa aktarım segment ön yükleme dosyalarını klasörle yazıyor (solve/__next.solve/__PAGE__.txt),
// istemci ise noktayla birleştirilmiş adı istiyor (solve/__next.solve.__PAGE__.txt). Eşleşme olmayınca Hosting 404 döner,
// konsolda hata çıkar ve gezinme tam sayfa yüklemeye düşer. Her segment dosyası istemcinin istediği adla da kopyalanır.
import { copyFile, readdir } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';

const out = join(process.cwd(), 'out');
let copied = 0;

async function walk(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name !== '_next') await walk(path);
      continue;
    }
    const parts = relative(out, path).split(sep);
    const start = parts.findIndex((part, index) => part.startsWith('__next.') && index < parts.length - 1);
    if (start < 0) continue;
    const alias = join(out, ...parts.slice(0, start), parts.slice(start).join('.'));
    await copyFile(path, alias);
    copied += 1;
  }
}

await walk(out);
console.log(`rsc-aliases: ${copied} segment dosyası istemci adıyla kopyalandı`);
