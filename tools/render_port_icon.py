"""Pack a supplied square cover into Android and iOS launcher icon sizes."""

from pathlib import Path

from PIL import Image, ImageOps


def render(source, output):
    source = Path(source)
    with Image.open(source) as image:
        cover = ImageOps.exif_transpose(image).convert("RGB")
    if abs(cover.width - cover.height) > min(cover.size) * 0.1:
        raise ValueError("A square or near-square cover is required")
    cover = ImageOps.pad(cover, (512, 512), Image.Resampling.LANCZOS, color="black")
    output.mkdir(parents=True, exist_ok=True)
    cover.save(output / "port-icon.png", optimize=True)

    android = output / "android"
    android.mkdir(exist_ok=True)
    canvas = (432, 432)
    cover.resize(canvas, Image.Resampling.LANCZOS).save(android / "port_icon.png", optimize=True)
    Image.new("RGB", canvas).save(android / "port_icon_background.png", optimize=True)
    # Keep the supplied artwork within the adaptive icon's 66 dp safe zone.
    foreground = Image.new("RGBA", canvas)
    inner = cover.resize((244, 244), Image.Resampling.LANCZOS)
    foreground.paste(inner, (94, 94))
    foreground.save(android / "port_icon_foreground.png", optimize=True)

    ios = output / "ios"
    ios.mkdir(exist_ok=True)
    for name, size in (("Icon60@2x.png", 120), ("Icon60@3x.png", 180),
                       ("Icon76@2x~ipad.png", 152), ("Icon83.5@2x~ipad.png", 167)):
        cover.resize((size, size), Image.Resampling.LANCZOS).save(ios / name, optimize=True)
