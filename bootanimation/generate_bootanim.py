#!/usr/bin/env python3
"""
Generates a flagship minimal 3-part OLED Material You Expressive bootanimation
(1080x2400 @ 60fps) for OneSpot OS:
  part0: Intro  (66 frames, plays once cleanly: c 1 0 part0)
  part1: Loop   (96 frames, seamless periodic loop: p 0 0 part1)
  part2: Outro  (48 frames, guaranteed completion lock-in & dissolve: c 1 0 part2)
"""

import math
import os
import zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = "/home/vaibhav/.gemini/antigravity/brain/46c6ff1e-54a0-4dc4-8e48-10595abcd4c6/scratch/bootanim_v2"
ART_DIR = "/home/vaibhav/.gemini/antigravity/brain/46c6ff1e-54a0-4dc4-8e48-10595abcd4c6"
ZIP_PATH = "/home/vaibhav/.gemini/antigravity/brain/46c6ff1e-54a0-4dc4-8e48-10595abcd4c6/scratch/bootanimation.zip"

SCREEN_W, SCREEN_H = 1080, 2400
ROI_W, ROI_H = 760, 1000
SS = 2
OX = (SCREEN_W - ROI_W) // 2
OY = (SCREEN_H - ROI_H) // 2

BLACK = (0, 0, 0)
M3_PRIMARY = (168, 199, 250)       # #A8C7FA  Pixel Sky Blue
M3_PRIMARY_DEEP = (102, 149, 232)  # #6695E8  Tonal Indigo-Blue
M3_TERTIARY = (208, 188, 255)      # #D0BCFF  Soft Lavender
M3_SECONDARY = (128, 203, 196)     # #80CBC4  Tonal Mint-Teal
M3_CONTAINER = (211, 227, 253)     # #D3E3FD  Bright Ice Accent
M3_TRACK = (32, 36, 44)            # #20242C  Hairline OLED surface track
M3_TEXT = (204, 209, 217)          # #CCD1D9  Subtle cool wordmark

N_PART0 = 66
N_PART1 = 96
N_PART2 = 48


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def spring_overshoot(t: float) -> float:
    t = max(0.0, min(1.0, t))
    if t == 0.0 or t == 1.0:
        return t
    raw = 1.0 - math.exp(-7.2 * t) * math.cos(9.4 * t)
    end = 1.0 - math.exp(-7.2) * math.cos(9.4)
    return raw / end


def scale_rgb(rgb, alpha: float):
    a = max(0.0, min(1.0, alpha))
    return (int(rgb[0] * a), int(rgb[1] * a), int(rgb[2] * a))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_rgb(c1, c2, t: float):
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def find_font(size: int):
    for path in (
        "/usr/share/fonts/truetype/noto/NotoSans-Medium.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT_WORDMARK = find_font(20 * SS)


def superellipse_points(cx: float, cy: float, rx: float, ry: float, power: float, rot_deg: float, steps: int = 128):
    """Generates smooth Material 3 Expressive squircle-to-circle vertices."""
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    exp = 2.0 / max(1.5, power)
    pts = []
    for k in range(steps):
        th = (2.0 * math.pi * k) / steps
        ct, st = math.cos(th), math.sin(th)
        x0 = math.copysign(abs(ct) ** exp, ct) * rx
        y0 = math.copysign(abs(st) ** exp, st) * ry
        pts.append((cx + x0 * cr - y0 * sr, cy + x0 * sr + y0 * cr))
    return pts


def draw_tapered_arc(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float,
                     start_deg: float, sweep_deg: float, max_w: float, head_rgb, tail_rgb, alpha: float):
    """Draws a liquid tapered Material You comet arc ending in a crisp rounded head."""
    if alpha <= 0.01 or abs(sweep_deg) < 2.0 or radius <= 2.0:
        return
    segs = max(14, int(abs(sweep_deg) / 4))
    prev_x, prev_y = None, None
    for s in range(segs + 1):
        u = s / segs  # 0 = tail, 1 = head
        ang = math.radians(start_deg + sweep_deg * u)
        px = cx + math.cos(ang) * radius
        py = cy + math.sin(ang) * radius
        if prev_x is not None:
            seg_a = alpha * (u ** 1.45)
            col = scale_rgb(lerp_rgb(tail_rgb, head_rgb, u), seg_a)
            w = max(1, int(round(max_w * (0.18 + 0.82 * u))))
            draw.line([(prev_x, prev_y), (px, py)], fill=col, width=w)
        prev_x, prev_y = px, py
    # Smooth circular cap at the leading tip
    end_ang = math.radians(start_deg + sweep_deg)
    hx = cx + math.cos(end_ang) * radius
    hy = cy + math.sin(end_ang) * radius
    hr = max_w * 0.56
    draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=scale_rgb(head_rgb, alpha))


def draw_tracked_text(draw: ImageDraw.ImageDraw, cx: float, cy: float, text: str, font, color, tracking: int):
    if color == (0, 0, 0):
        return
    widths = [draw.textlength(ch, font=font) for ch in text]
    total_w = sum(widths) + tracking * (len(text) - 1)
    x = cx - total_w / 2.0
    for ch, w in zip(text, widths):
        draw.text((x, cy), ch, font=font, fill=color, anchor="lm")
        x += w + tracking


def render_v2_roi(
    *,
    squircle_r: float,
    squircle_power: float,
    squircle_rot: float,
    squircle_alpha: float,
    core_r: float,
    core_alpha: float,
    outer_track_r: float,
    outer_track_alpha: float,
    comet1_start: float,
    comet1_sweep: float,
    comet2_start: float,
    comet2_sweep: float,
    inner_arc_start: float,
    inner_arc_sweep: float,
    comet_alpha: float,
    text_alpha: float,
    bar_width: float,
    bar_alpha: float,
    halo_r: float = 0.0,
    halo_alpha: float = 0.0,
) -> Image.Image:
    w_ss, h_ss = ROI_W * SS, ROI_H * SS
    img = Image.new("RGB", (w_ss, h_ss), BLACK)
    cx = w_ss / 2.0
    cy = h_ss * 0.43

    # Smooth Gaussian radial bloom background (band-free on OLED)
    if halo_alpha > 0.01 and halo_r > 2.0:
        max_r = int(math.ceil(halo_r * SS * 1.45))
        x0 = max(0, int(cx - max_r))
        x1 = min(w_ss, int(cx + max_r))
        y0 = max(0, int(cy - max_r))
        y1 = min(h_ss, int(cy + max_r))
        if x1 > x0 and y1 > y0:
            yy, xx = np.ogrid[y0:y1, x0:x1]
            dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
            sigma2 = (halo_r * SS * 0.44) ** 2
            glow = np.exp(-dist2 / max(1.0, 2.0 * sigma2)) * (halo_alpha * 0.24)
            patch = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.uint8)
            for ch in range(3):
                patch[..., ch] = np.clip(glow * M3_PRIMARY[ch], 0, 255).astype(np.uint8)
            img.paste(Image.fromarray(patch, mode="RGB"), (x0, y0))

    draw = ImageDraw.Draw(img)

    # 1. Faint hairline orbital track
    if outer_track_alpha > 0.01 and outer_track_r > 4.0:
        tr = outer_track_r * SS
        draw.ellipse(
            [cx - tr, cy - tr, cx + tr, cy + tr],
            outline=scale_rgb(M3_TRACK, outer_track_alpha),
            width=max(1, int(2.2 * SS)),
        )

    # 2. Outer Material You dual tapered comet arcs (clockwise)
    if comet_alpha > 0.01:
        draw_tapered_arc(
            draw, cx, cy, outer_track_r * SS,
            comet1_start, comet1_sweep, 4.6 * SS,
            M3_PRIMARY, M3_PRIMARY_DEEP, comet_alpha,
        )
        draw_tapered_arc(
            draw, cx, cy, outer_track_r * SS,
            comet2_start, comet2_sweep, 4.6 * SS,
            M3_TERTIARY, M3_PRIMARY, comet_alpha * 0.92,
        )
        # Counter-rotating inner tonal mint arc
        draw_tapered_arc(
            draw, cx, cy, (outer_track_r - 17.0) * SS,
            inner_arc_start, inner_arc_sweep, 3.2 * SS,
            M3_SECONDARY, M3_TRACK, comet_alpha * 0.85,
        )

    # 3. Expressive Material 3 morphing Squircle ↔ Circle aperture ring
    if squircle_alpha > 0.01 and squircle_r > 2.0:
        pts = superellipse_points(cx, cy, squircle_r * SS, squircle_r * SS, squircle_power, squircle_rot)
        draw.polygon(pts, outline=scale_rgb(M3_CONTAINER, squircle_alpha), width=max(1, int(3.8 * SS)))

    # 4. Crisp OneSpot center focal dot (fades gracefully when tiny so zero center artifact)
    if core_alpha > 0.04 and core_r > 1.5:
        r_ss = core_r * SS
        draw.ellipse(
            [cx - r_ss, cy - r_ss, cx + r_ss, cy + r_ss],
            fill=scale_rgb(M3_CONTAINER, core_alpha),
        )
        cut = max(0.0, min(1.0, (core_r - 8.5) / 6.0)) * core_alpha
        ir = r_ss * 0.40 * cut
        if ir > 2.0 * SS:
            draw.ellipse(
                [cx - ir, cy - ir, cx + ir, cy + ir],
                fill=lerp_rgb(BLACK, M3_PRIMARY_DEEP, core_alpha * 0.25),
            )

    # 5. Tracked "ONESPOT" wordmark + ultra-minimal 1.5px accent hairline
    if text_alpha > 0.01:
        ty = cy + 174.0 * SS
        draw_tracked_text(
            draw, cx, ty, "ONESPOT", FONT_WORDMARK,
            scale_rgb(M3_TEXT, text_alpha), tracking=15 * SS,
        )
    if bar_alpha > 0.01 and bar_width > 2.0:
        by = cy + 206.0 * SS
        bw = (bar_width * SS) / 2.0
        bh = 1.4 * SS
        draw.rounded_rectangle(
            [cx - bw, by - bh, cx + bw, by + bh],
            radius=bh,
            fill=scale_rgb(M3_PRIMARY, bar_alpha * 0.55),
        )

    return img.resize((ROI_W, ROI_H), Image.Resampling.LANCZOS)


def save_full_frame(roi_img: Image.Image, path: str, canvas: Image.Image):
    canvas.paste(roi_img, (OX, OY))
    canvas.save(path, format="PNG", optimize=True)


def frame_part0(i: int) -> Image.Image:
    """Intro: silence -> M3 squircle springs in tilted 45deg, unwinds to 0 -> comet arcs bloom out."""
    t = i / (N_PART0 - 1)
    if t < 0.06:
        return Image.new("RGB", (ROI_W, ROI_H), BLACK)

    s_t = max(0.0, min(1.0, (t - 0.06) / 0.52))
    s_sp = spring_overshoot(s_t)
    squircle_r = 38.0 * s_sp
    squircle_power = lerp(4.0, 3.2, ease_in_out_cubic(s_t))
    squircle_rot = lerp(45.0, 0.0, ease_out_cubic(s_t))
    squircle_a = ease_out_cubic(min(1.0, s_t * 2.4))

    core_t = max(0.0, min(1.0, (t - 0.16) / 0.44))
    core_r = 14.5 * spring_overshoot(core_t)
    core_a = ease_out_cubic(min(1.0, core_t * 2.0))

    orb_t = max(0.0, min(1.0, (t - 0.34) / 0.66))
    orb_e = ease_in_out_cubic(orb_t)
    outer_r = lerp(44.0, 82.0, ease_out_cubic(orb_t))
    outer_track_a = ease_out_cubic(orb_t)
    comet_a = ease_out_cubic(min(1.0, orb_t * 1.5))

    # End state (t=1.0) MUST match part1(0) identically!
    comet1_start = lerp(-150.0, -90.0, orb_e)
    comet1_sweep = lerp(12.0, 108.0, orb_e)
    comet2_start = comet1_start + 180.0
    comet2_sweep = comet1_sweep * 0.85
    inner_start = lerp(120.0, 45.0, orb_e)
    inner_sweep = lerp(-8.0, -78.0, orb_e)

    text_t = max(0.0, min(1.0, (t - 0.54) / 0.46))
    text_e = ease_out_cubic(text_t)
    bar_w = lerp(0.0, 46.0, text_e)

    return render_v2_roi(
        squircle_r=squircle_r,
        squircle_power=squircle_power,
        squircle_rot=squircle_rot,
        squircle_alpha=squircle_a,
        core_r=core_r,
        core_alpha=core_a,
        outer_track_r=outer_r,
        outer_track_alpha=outer_track_a,
        comet1_start=comet1_start,
        comet1_sweep=comet1_sweep,
        comet2_start=comet2_start,
        comet2_sweep=comet2_sweep,
        inner_arc_start=inner_start,
        inner_arc_sweep=inner_sweep,
        comet_alpha=comet_a,
        text_alpha=text_e * 0.90,
        bar_width=bar_w,
        bar_alpha=text_e,
        halo_r=65.0 * (1.0 - orb_e) if orb_t > 0 else 0.0,
        halo_alpha=0.22 * math.sin(math.pi * s_t),
    )


def frame_part1(i: int) -> Image.Image:
    """Seamless 60fps loop: continuous 360/720 rotation + M3 squircle-circle breathing morph."""
    u = i / N_PART1  # [0, 1)
    theta = 2.0 * math.pi * u
    breath = 0.5 - 0.5 * math.cos(theta)
    wave2 = 0.5 - 0.5 * math.cos(2.0 * theta)

    squircle_r = 38.0 + 3.5 * math.sin(theta)
    squircle_power = 3.2 - 1.2 * breath  # Morphs 3.2 (squircle) <-> 2.0 (pure circle)
    squircle_rot = 90.0 * u              # 90deg symmetry = zero seam at u=1
    core_r = 14.5 + 2.2 * math.sin(theta)

    # Smooth angular velocity modulation (gentle whip feel)
    rot_phase = 360.0 * u + 18.0 * math.sin(theta)
    comet1_start = -90.0 + rot_phase
    comet1_sweep = 108.0 + 32.0 * wave2
    comet2_start = comet1_start + 180.0
    comet2_sweep = comet1_sweep * 0.85

    inner_start = 45.0 - 360.0 * u - 14.0 * math.sin(theta)
    inner_sweep = -78.0 - 28.0 * wave2

    return render_v2_roi(
        squircle_r=squircle_r,
        squircle_power=squircle_power,
        squircle_rot=squircle_rot,
        squircle_alpha=1.0,
        core_r=core_r,
        core_alpha=1.0,
        outer_track_r=82.0 + 3.0 * breath,
        outer_track_alpha=1.0 - 0.25 * breath,
        comet1_start=comet1_start,
        comet1_sweep=comet1_sweep,
        comet2_start=comet2_start,
        comet2_sweep=comet2_sweep,
        inner_arc_start=inner_start,
        inner_arc_sweep=inner_sweep,
        comet_alpha=1.0,
        text_alpha=0.90 - 0.14 * breath,
        bar_width=46.0 + 22.0 * breath,
        bar_alpha=1.0 - 0.25 * breath,
    )


def frame_part2(i: int) -> Image.Image:
    """Guaranteed outro (c 1 0 part2): arcs snap cleanly inward -> crisp pulse -> smooth OLED dissolve."""
    t = i / (N_PART2 - 1)
    snap_t = ease_in_out_cubic(min(1.0, t / 0.52))

    outer_r = lerp(82.0, 34.0, snap_t)
    outer_track_a = 1.0 - ease_out_cubic(min(1.0, t / 0.42))
    comet_a = 1.0 - ease_in_out_cubic(max(0.0, min(1.0, (t - 0.28) / 0.28)))

    squircle_r = lerp(38.0, 22.0, snap_t)
    squircle_a = 1.0 - ease_in_out_cubic(max(0.0, min(1.0, (t - 0.36) / 0.24)))
    squircle_rot = lerp(0.0, 45.0, snap_t)

    text_a = 0.90 * (1.0 - ease_out_cubic(min(1.0, t / 0.36)))
    bar_w = lerp(46.0, 0.0, ease_out_cubic(min(1.0, t / 0.36)))

    if t < 0.48:
        core_r = lerp(14.5, 22.0, ease_out_cubic(t / 0.48))
        core_a = 1.0
        halo_r = lerp(0.0, 48.0, t / 0.48)
        halo_a = 0.18 * (t / 0.48)
    else:
        fade_t = (t - 0.48) / 0.52
        fade_e = ease_in_out_cubic(fade_t)
        core_r = lerp(22.0, 3.0, fade_e)
        core_a = 1.0 - fade_e
        halo_r = lerp(48.0, 130.0, ease_out_cubic(fade_t))
        halo_a = 0.45 * math.sin(math.pi * fade_t) * (1.0 - 0.3 * fade_t)

    return render_v2_roi(
        squircle_r=squircle_r,
        squircle_power=lerp(3.2, 2.0, snap_t),
        squircle_rot=squircle_rot,
        squircle_alpha=squircle_a,
        core_r=core_r,
        core_alpha=core_a,
        outer_track_r=outer_r,
        outer_track_alpha=outer_track_a,
        comet1_start=-90.0 + 140.0 * snap_t,
        comet1_sweep=lerp(108.0, 16.0, snap_t),
        comet2_start=90.0 + 140.0 * snap_t,
        comet2_sweep=lerp(91.8, 12.0, snap_t),
        inner_arc_start=45.0 - 110.0 * snap_t,
        inner_arc_sweep=lerp(-78.0, -10.0, snap_t),
        comet_alpha=comet_a,
        text_alpha=text_a,
        bar_width=bar_w,
        bar_alpha=text_a,
        halo_r=halo_r,
        halo_alpha=halo_a,
    )


def main():
    for part in ("part0", "part1", "part2"):
        pdir = os.path.join(OUT_DIR, part)
        os.makedirs(pdir, exist_ok=True)
        for old in os.listdir(pdir):
            os.remove(os.path.join(pdir, old))

    with open(os.path.join(OUT_DIR, "desc.txt"), "w", encoding="ascii") as f:
        f.write(f"{SCREEN_W} {SCREEN_H} 60\n")
        f.write("c 1 0 part0\n")
        f.write("p 0 0 part1\n")
        f.write("c 1 0 part2\n")

    canvas = Image.new("RGB", (SCREEN_W, SCREEN_H), BLACK)
    specs = [
        ("part0", N_PART0, frame_part0),
        ("part1", N_PART1, frame_part1),
        ("part2", N_PART2, frame_part2),
    ]
    samples = {
        ("part0", 14), ("part0", 36), ("part0", 65),
        ("part1", 24), ("part1", 48), ("part1", 72),
        ("part2", 14), ("part2", 26), ("part2", 40),
    }

    preview_rois = []
    gif_frames = []
    for part, count, fn in specs:
        for i in range(count):
            roi = fn(i)
            save_full_frame(roi, os.path.join(OUT_DIR, part, f"{i:04d}.png"), canvas)
            if i % 2 == 0:
                gif_frames.append(roi.resize((380, 500), Image.Resampling.LANCZOS))
            if (part, i) in samples:
                preview_rois.append((f"{part} #{i}", roi))

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.write(os.path.join(OUT_DIR, "desc.txt"), "desc.txt")
        for part, _, _ in specs:
            pdir = os.path.join(OUT_DIR, part)
            for fname in sorted(os.listdir(pdir)):
                zf.write(os.path.join(pdir, fname), f"{part}/{fname}")

    cols, rows = 3, 3
    cw, ch = 360, 440
    strip = Image.new("RGB", (cols * cw, rows * ch), (12, 13, 16))
    sdraw = ImageDraw.Draw(strip)
    label_font = find_font(20)
    for idx, (label, roi) in enumerate(preview_rois):
        r, c = divmod(idx, cols)
        x0, y0 = c * cw, r * ch
        crop = roi.crop((130, 120, ROI_W - 130, ROI_H - 220)).resize((cw - 16, ch - 44), Image.Resampling.LANCZOS)
        strip.paste(crop, (x0 + 8, y0 + 8))
        sdraw.rectangle([x0 + 8, y0 + 8, x0 + cw - 8, y0 + ch - 36], outline=(38, 42, 50), width=1)
        sdraw.text((x0 + cw // 2, y0 + ch - 18), label, font=label_font, fill=M3_TEXT, anchor="mm")

    strip.save(os.path.join(ART_DIR, "bootanim_storyboard.png"), format="PNG")
    gif_frames[0].save(
        os.path.join(ART_DIR, "bootanim_preview.gif"),
        save_all=True,
        append_images=gif_frames[1:],
        duration=33,
        loop=0,
        optimize=True,
    )
    print("V2_DONE:", ZIP_PATH, "size_mb=", round(os.path.getsize(ZIP_PATH) / (1024 * 1024), 2))


if __name__ == "__main__":
    main()
