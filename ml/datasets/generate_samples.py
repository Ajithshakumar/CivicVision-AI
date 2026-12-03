"""Generate sample demonstration images for SIH testing and evaluation."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent / "sample_images"


def create_samples():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "sample_pothole.jpg": ("pothole", (72, 75, 80)),
        "sample_multi_defect_road.jpg": ("multi", (75, 78, 84)),
        "sample_waterlogging.jpg": ("water", (70, 80, 92)),
        "sample_manhole.jpg": ("manhole", (74, 74, 78)),
        "sample_garbage_pile.jpg": ("garbage", (90, 88, 82)),
        "sample_after_repair.jpg": ("repaired", (68, 72, 78)),
    }

    for fname, (kind, bg) in specs.items():
        w, h = 800, 520
        img = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w, 120], fill=(175, 205, 230))
        d.line([0, 320, w, 320], fill=(235, 230, 200), width=6)

        if kind == "pothole":
            d.ellipse([260, 230, 540, 410], fill=(24, 26, 30), outline=(120, 110, 100), width=8)
            d.ellipse([300, 260, 500, 380], fill=(16, 17, 20))
        elif kind == "multi":
            d.ellipse([140, 240, 330, 370], fill=(24, 26, 30), outline=(115, 108, 102), width=6)
            d.ellipse([480, 270, 670, 410], fill=(28, 30, 34), outline=(115, 108, 102), width=6)
            d.line([(330, 300), (490, 340)], fill=(20, 20, 22), width=8)
        elif kind == "water":
            d.polygon([(80, 240), (720, 245), (760, 480), (40, 480)], fill=(42, 92, 152))
            d.ellipse([180, 300, 620, 410], outline=(160, 210, 245), width=4)
        elif kind == "manhole":
            d.ellipse([310, 250, 490, 400], fill=(15, 15, 18), outline=(145, 135, 125), width=10)
        elif kind == "garbage":
            for x, y, r, c in [
                (270, 320, 55, (150, 112, 72)),
                (360, 300, 65, (190, 150, 85)),
                (450, 330, 58, (88, 130, 72)),
                (390, 360, 52, (175, 80, 65)),
            ]:
                d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        elif kind == "repaired":
            # Smooth freshly paved asphalt patch
            d.rectangle([220, 210, 580, 430], fill=(54, 58, 64), outline=(80, 84, 90), width=3)

        img.save(OUT_DIR / fname, format="JPEG", quality=90)
    print(f"Generated {len(specs)} sample images in {OUT_DIR}")


if __name__ == "__main__":
    create_samples()
