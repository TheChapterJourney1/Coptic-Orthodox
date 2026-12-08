#!/usr/bin/env python3
"""Create a smaller responsive WebP derivative of the homepage hero image.

The original file is never modified. The generated asset is limited to
600 pixels wide for the 200-240 CSS pixel display on high-density screens.
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image

SOURCE = Path("assets/img/hero.webp")
OUTPUT = Path("assets/img/hero-small.webp")
MAX_WIDTH = 480
QUALITY = 72


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Missing source image: {SOURCE}")

    original_size = SOURCE.stat().st_size
    with Image.open(SOURCE) as source:
        source.load()
        if source.width <= MAX_WIDTH:
            raise ValueError(
                f"Source image is already {source.width}px wide; "
                f"expected a source wider than {MAX_WIDTH}px"
            )
        image = source.copy()
        image.thumbnail((MAX_WIDTH, MAX_WIDTH), Image.Resampling.LANCZOS)

        has_alpha = "A" in image.getbands() or "transparency" in image.info
        image = image.convert("RGBA" if has_alpha else "RGB")
        save_options = {"format": "WEBP", "quality": QUALITY, "method": 6}
        if source.info.get("icc_profile"):
            save_options["icc_profile"] = source.info["icc_profile"]
        image.save(OUTPUT, **save_options)

    optimized_size = OUTPUT.stat().st_size
    if optimized_size >= original_size:
        OUTPUT.unlink(missing_ok=True)
        raise RuntimeError(
            f"Responsive derivative is not smaller ({optimized_size} >= {original_size} bytes)"
        )

    saving = original_size - optimized_size
    percent = saving / original_size * 100
    print(
        f"Created {OUTPUT}: {image.width}x{image.height}, "
        f"{optimized_size:,} bytes (saved {saving:,} bytes / {percent:.1f}%)."
    )


if __name__ == "__main__":
    main()
