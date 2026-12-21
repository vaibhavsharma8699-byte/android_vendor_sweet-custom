#!/usr/bin/env python3
"""Generates a 60 FPS 1080x1080 AMOLED spring-physics bootanimation.zip."""
import math
import os
import shutil
import zipfile
from PIL import Image, ImageDraw, ImageFilter

SIZE, CENTER, FPS = 1080, 540, 60
INTRO_FRAMES, LOOP_FRAMES, OUTRO_FRAMES = 72, 96, 24
OUT_DIR = "bootanim_build"
ZIP_PATHS = ("bootanimation.zip", "bootanimation-dark.zip")
RING_COLOR = (168, 199, 250)
GLOW_COLOR = (99, 102, 241)
DOT_COLOR = (232, 240, 254)


def spring_ease(t: float) -> float:
    raw = 1.0 - math.exp(-7.0 * t) * math.cos(10.5 * t)
    end = 1.0 - math.exp(-7.0) * math.cos(10.5)
    return raw / end


def render_frame(
    ring_r: float,
    ring_w: float,
    core_r: float,
    alpha: float,
    orbit_angle: float | None = None,
    glow_strength: float = 1.0,
) -> Image.Image:
    base = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 255))
    if alpha <= 0.01:
        return base.convert("RGB")
    glow_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sharp_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    g_draw, s_draw = ImageDraw.Draw(glow_layer), ImageDraw.Draw(sharp_layer)
    a_ring = max(0, min(255, int(255 * alpha)))
    a_glow = max(0, min(255, int(170 * alpha * glow_strength)))

    if ring_r > 4:
        bbox = [CENTER - ring_r, CENTER - ring_r, CENTER + ring_r, CENTER + ring_r]
        g_draw.ellipse(bbox, outline=(*GLOW_COLOR, a_glow), width=max(1, int(ring_w * 2.2)))
        s_draw.ellipse(bbox, outline=(*RING_COLOR, a_ring), width=max(1, int(ring_w)))

    if core_r > 1:
        cbox = [CENTER - core_r, CENTER - core_r, CENTER + core_r, CENTER + core_r]
        g_draw.ellipse(cbox, fill=(*RING_COLOR, max(0, min(255, int(190 * alpha)))))
        s_draw.ellipse(cbox, fill=(*DOT_COLOR, a_ring))

    if orbit_angle is not None and ring_r > 20:
        ox = CENTER + ring_r * math.cos(orbit_angle)
        oy = CENTER + ring_r * math.sin(orbit_angle)
        g_draw.ellipse(
            [ox - 24, oy - 24, ox + 24, oy + 24],
            fill=(*DOT_COLOR, max(0, min(255, int(200 * alpha)))),
        )
        s_draw.ellipse([ox - 14, oy - 14, ox + 14, oy + 14], fill=(*DOT_COLOR, a_ring))

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=28))
    return Image.alpha_composite(Image.alpha_composite(base, glow_layer), sharp_layer).convert("RGB")


def main() -> None:
    if os.path.exists(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    for part in ("part0", "part1", "part2"):
        os.makedirs(os.path.join(OUT_DIR, part), exist_ok=True)

    base_ring, base_core = 165.0, 34.0

    # part0: spring-eased intro expansion
    for i in range(INTRO_FRAMES):
        t = (i + 1) / INTRO_FRAMES
        e = spring_ease(t)
        ring_r = max(1.0, base_ring * e)
        ring_w = 10.0 + 4.0 * math.sin(t * math.pi)
        core_r = max(1.0, base_core * e)
        alpha = min(1.0, t * 2.2)
        orbit = -math.pi / 2.0 + (t * 0.45 * math.pi)
        img = render_frame(ring_r, ring_w, core_r, alpha, orbit_angle=orbit, glow_strength=0.8 + 0.4 * t)
        img.save(os.path.join(OUT_DIR, "part0", f"{i:04d}.png"), format="PNG", compress_level=6)

    # part1: seamless 60 FPS breathing & orbital loop
    for i in range(LOOP_FRAMES):
        t = i / LOOP_FRAMES
        pulse = math.sin(2.0 * math.pi * t)
        ring_r = base_ring + 8.0 * pulse
        ring_w = 10.0 + 1.5 * math.cos(2.0 * math.pi * t)
        core_r = base_core + 4.0 * math.sin(2.0 * math.pi * t + 0.4)
        orbit = -math.pi / 2.0 + 0.45 * math.pi + 2.0 * math.pi * t
        img = render_frame(ring_r, ring_w, core_r, 1.0, orbit_angle=orbit, glow_strength=1.0 + 0.25 * pulse)
        img.save(os.path.join(OUT_DIR, "part1", f"{i:04d}.png"), format="PNG", compress_level=6)

    # part2: clean fade-out settle to pure AMOLED black
    for i in range(OUTRO_FRAMES):
        t = (i + 1) / OUTRO_FRAMES
        alpha = max(0.0, 1.0 - t)
        ring_r = base_ring + 22.0 * t
        core_r = max(0.0, base_core * (1.0 - 0.5 * t))
        orbit = -math.pi / 2.0 + 0.45 * math.pi + 0.25 * math.pi * t
        img = render_frame(ring_r, 10.0 * alpha, core_r, alpha, orbit_angle=orbit, glow_strength=alpha)
        img.save(os.path.join(OUT_DIR, "part2", f"{i:04d}.png"), format="PNG", compress_level=6)

    desc_path = os.path.join(OUT_DIR, "desc.txt")
    with open(desc_path, "w", encoding="ascii", newline="\n") as f:
        f.write(f"{SIZE} {SIZE} {FPS}\n")
        f.write("p 1 0 part0\n")
        f.write("c 0 0 part1\n")
        f.write("p 1 0 part2\n")

    primary_zip = ZIP_PATHS[0]
    with zipfile.ZipFile(primary_zip, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.write(desc_path, "desc.txt")
        for part in ("part0", "part1", "part2"):
            part_dir = os.path.join(OUT_DIR, part)
            for fname in sorted(os.listdir(part_dir)):
                zf.write(os.path.join(part_dir, fname), f"{part}/{fname}")

    for extra_zip in ZIP_PATHS[1:]:
        shutil.copy2(primary_zip, extra_zip)
    shutil.rmtree(OUT_DIR)
    print(f"Generated {ZIP_PATHS} at {SIZE}x{SIZE}@{FPS}fps (ZIP_STORED)")


if __name__ == "__main__":
    main()
