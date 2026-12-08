"""RELEASE-MATH-V1 §5: maskottan PWA ve Safari simgelerini üretir (Pillow; belirlenimci).

    python -m scripts.generate_pwa_icons          # dosyaları yazar
    python -m scripts.generate_pwa_icons --check  # dosyalar güncel değilse çıkış kodu 1

Maskot önce saydam kenarlarından kırpılır. iOS saydamlığı siyaha çevirdiği için ``apple-icon.png`` ve maskelenebilir
simge opak marka zemini (#f6f1e7) taşır. Aynı girdiden her çalıştırmada aynı pikseller üretilir; --check pikselleri karşılaştırır (zlib baytları platforma göre değişir).
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "apps/web/public/teacherai-mascot.png"
BACKGROUND = (0xF6, 0xF1, 0xE7, 255)
# (yol, kenar, iç boşluk oranı her yanda, opak zemin)
TARGETS = (
    ("apps/web/app/apple-icon.png", 180, 0.12, True),
    ("apps/web/app/icon.png", 512, 0.08, False),
    ("apps/web/public/icons/icon-192.png", 192, 0.08, False),
    ("apps/web/public/icons/icon-512.png", 512, 0.08, False),
    ("apps/web/public/icons/icon-maskable-512.png", 512, 0.20, True),  # maskot merkezdeki %60 içinde (%80 güvenli alan)
)
FAVICON = "apps/web/app/favicon.ico"
FAVICON_SIZES = ((16, 16), (32, 32), (48, 48))


def mascot() -> Image.Image:
    image = Image.open(SOURCE).convert("RGBA")
    return image.crop(image.getbbox())


def render(size: int, padding: float, opaque: bool) -> Image.Image:
    art = mascot()
    inner = round(size * (1 - 2 * padding))
    scale = min(inner / art.width, inner / art.height)
    art = art.resize((max(1, round(art.width * scale)), max(1, round(art.height * scale))), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), BACKGROUND if opaque else (0, 0, 0, 0))
    canvas.alpha_composite(art, ((size - art.width) // 2, (size - art.height) // 2))
    return canvas.convert("RGB") if opaque else canvas


def encode(image: Image.Image, fmt: str, **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, optimize=True, **options)
    return buffer.getvalue()


def outputs() -> dict[str, bytes]:
    files = {path: encode(render(size, padding, opaque), "PNG") for path, size, padding, opaque in TARGETS}
    files[FAVICON] = encode(render(48, 0.04, False), "ICO", sizes=FAVICON_SIZES)
    return files


def pixels(data: bytes) -> list[tuple]:
    """Görüntünün kendisi: her kare (ICO'da her boyut) için boyut, kip ve piksel baytları. PNG/ICO sıkıştırma baytları
    platformun zlib sürümüne göre değişir (Windows ≠ Linux CI); denetim kodlanmış baytları değil pikselleri karşılaştırır."""
    image = Image.open(io.BytesIO(data))
    if image.format == "ICO":
        frames = []
        for size in sorted(image.ico.sizes()):
            frame = image.ico.getimage(size).convert("RGBA")
            frames.append((frame.size, frame.mode, frame.tobytes()))
        return frames
    return [(image.size, image.mode, image.tobytes())]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    stale = []
    for path, data in outputs().items():
        target = ROOT / path
        if args.check:
            if not target.exists() or pixels(target.read_bytes()) != pixels(data):
                stale.append(path)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    for path in stale:
        print(f"SORUN: güncel değil: {path} (python -m scripts.generate_pwa_icons)")
    print(f"{len(TARGETS) + 1} simge {'denetlendi' if args.check else 'yazıldı'}.")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
