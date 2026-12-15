#!/usr/bin/env python3
"""Create responsive WebP derivatives of the homepage hero image.

The original file is never modified. The 200px variant serves standard-density
mobile screens; the 480px variant covers high-density mobile and tablet screens.
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image

SOURCE = Path("assets/img/hero.webp")
DERIVATIVES = (
    (Path("assets/img/hero-200.webp"), 200, 70),
    (Path("assets/img/hero-280.webp"), 280, 71),
    (Path("assets/img/hero-small.webp"), 480, 72),
)


def save_derivative(source: Image.Image, output: Path, max_width: int, quality: int, original_size: int) -> int:
    image = source.copy()
    image.thumbnail((max_width, max_width), Image.Resampling.LANCZOS)
    has_alpha = "A" in image.getbands() or "transparency" in image.info
    image = image.convert("RGBA" if has_alpha else "RGB")
    save_options = {"format": "WEBP", "quality": quality, "method": 6}
    if source.info.get("icc_profile"):
        save_options["icc_profile"] = source.info["icc_profile"]
    image.save(output, **save_options)

    optimized_size = output.stat().st_size
    if optimized_size >= original_size:
        output.unlink(missing_ok=True)
        raise RuntimeError(
            f"Responsive derivative is not smaller ({optimized_size} >= {original_size} bytes): {output}"
        )
    print(f"Created {output}: {image.width}x{image.height}, {optimized_size:,} bytes.")
    return optimized_size


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Missing source image: {SOURCE}")

    original_size = SOURCE.stat().st_size
    with Image.open(SOURCE) as source:
        source.load()
        if source.width <= max(width for _, width, _ in DERIVATIVES):
            raise ValueError(
                f"Source image is already {source.width}px wide; "
                f"expected a source wider than {max(width for _, width, _ in DERIVATIVES)}px"
            )
        sizes = [
            save_derivative(source, output, width, quality, original_size)
            for output, width, quality in DERIVATIVES
        ]

    if sizes[0] >= sizes[1]:
        raise RuntimeError("The 200px hero derivative should be smaller than the 480px derivative.")


if __name__ == "__main__":
    main()
