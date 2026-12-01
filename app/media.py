from __future__ import annotations
import hashlib
import os
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

class MediaError(ValueError):
    pass

def normalize_to_png(image: Image.Image, target: Path) -> None:
    image = ImageOps.exif_transpose(image)
    has_alpha = 'A' in image.getbands() or (image.mode == 'P' and 'transparency' in image.info)
    image = image.convert('RGBA' if has_alpha else 'RGB')
    partial = target.with_suffix('.partial')
    try:
        image.save(partial, format='PNG', optimize=True)
        os.replace(partial, target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise

def prepare_pngs(images: tuple[Path, ...], runtime: Path) -> list[Path]:
    cache_root = runtime / "image-cache"
    cache_root.mkdir(parents=True, exist_ok=True)
    output = []
    for item in images:
        if item.suffix.lower() == ".png":
            output.append(item.resolve())
            continue
        st = item.stat()
        digest = hashlib.sha256(f"{item.resolve()}:{st.st_mtime_ns}:{st.st_size}".encode()).hexdigest()[:24]
        target = cache_root / f"{digest}.png"
        if not target.is_file():
            try:
                with Image.open(item) as im:
                    normalize_to_png(im, target)
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                raise MediaError(f"无法转换 {item.name}：{exc}") from exc
        output.append(target)
    return output
