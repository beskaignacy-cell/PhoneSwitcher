"""Procedural materials in the game's DDS format for the four phone finishes."""

import io
import struct

import numpy as np
from PIL import Image, ImageDraw

# satin frame, back glass, camera housing, diamond cut edge, badge, shadow, sheen for wallpaper
tones = {
    15: ["F19CB6", "FFD3E0", "FFB8CA", "FFE6E9", "CD6985", "B3647C", "FF92AA"],
    17: ["2D2E32", "1D1D21", "222427", "7A7A81", "494950", "101115", "87ACFA"],
    175: ["EA600F", "FF8439", "F27321", "FFA65B", "AD420C", "A3380B", "FF7730"],
    185: ["742137", "872D48", "81243F", "B8566D", "4A1026", "360E1C", "FF3B72"],
}


def col(h):
    return np.array([int(h[i : i + 2], 16) for i in [0, 2, 4]], float)


def dds(a, path, mips=1):
    a = np.uint8(np.clip(a, 0, 255))
    result = bytearray()
    for i in range(mips):
        buf = io.BytesIO()
        Image.fromarray(a).save(buf, format="DDS", pixel_format="DXT1")
        chunk = buf.getvalue()
        assert (
            chunk[84:88] == b"DXT1" and len(chunk) == 128 + a.shape[0] * a.shape[1] // 2
        )
        result.extend(chunk[128:] if i else chunk)
        if i + 1 < mips:
            a = np.uint8(
                a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).mean(axis=(1, 3))
            )
    if mips > 1:
        struct.pack_into("<I", result, 8, 0x000A1007)
        struct.pack_into("<I", result, 28, mips)
        struct.pack_into("<I", result, 108, 0x401008)
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(result)


def badge():
    def bezier(start, *curves):
        cur = np.array(start)
        p = []
        for loop in curves:
            b, c, end = np.array(loop).reshape(3, 2)
            for t in (0, 0.2, 0.4, 0.6, 0.8):
                r = 1 - t
                p.append(
                    cur * r**3 + 3 * b * r * r * t + 3 * c * r * t * t + end * t**3
                )
            cur = end
        return (np.array(p) - [50, 55]) / [100, -100]

    apple = bezier(
        (50, 28),
        (62, 24, 76, 15, 91, 34),
        (74, 44, 74, 65, 94, 73),
        (90, 85, 79, 103, 71, 104),
        (65, 105, 58, 100, 51, 100),
        (43, 100, 38, 105, 31, 104),
        (21, 103, 4, 76, 5, 55),
        (5, 34, 18, 22, 32, 22),
        (38, 22, 45, 26, 50, 28),
    )
    leaf = bezier((49, 22), (48, 11, 57, -1, 71, -2), (71, 9, 61, 23, 49, 22))
    return apple, leaf


def logo_mask(height, width, cx, cy, sw, sh):
    mask = Image.new("L", (width, height))
    canvas = ImageDraw.Draw(mask)
    for loop in badge():
        canvas.polygon([tuple(p) for p in (loop * [sw, -sh] + [cx, cy])], fill=255)
    return np.asarray(mask, dtype=float)[:, :, None] / 255.0


def atlas(style, path):
    colors = tones[style][:6] + [
        "090A0C",
        "141519",
        "383C46",
        "777980",
        "EDECE6",
        "FFEDCE",
        "CBD1D9",
        "141822",
        "020305",
        "333746",
    ]
    a = np.zeros((256, 256, 3))
    for k, color in enumerate(colors):
        y, x = divmod(k, 4)
        a[y * 64 : (y + 1) * 64, x * 32 : (x + 1) * 32, :] = col(color)
    # concentric optical coatings, iris and asymmetric reflections
    y, x = (np.indices((128, 128)) + 0.5 - 64) / 58
    r = np.hypot(x, y)
    t = np.arctan2(y, x)
    lens = np.zeros((128, 128, 3)) + col("080A10")

    def glow(val, h):
        nonlocal lens
        lens += val[:, :, None] * col(h)

    def ring(r0, sd):
        return np.exp(-(((r - r0) / sd) ** 2))

    glow(ring(0.95, 0.027) * (0.53 + 0.33 * np.sin(t + 2)), "9296A2")
    glow(ring(0.8, 0.028), "131521")
    glow(ring(0.51, 0.095) * (0.55 + 0.35 * np.sin(2 * t)), "242638")
    glow(ring(0.37, 0.021) * (0.5 + 0.5 * np.cos(t)), "242940")
    glow(ring(0.28, 0.11) * (0.45 + 0.45 * np.cos(2 * t - 1.6)), "315185")
    glow(ring(0.15, 0.024) * (0.5 + 0.4 * np.cos(t)), "211945")
    glow(np.exp(-((x + 0.16) ** 2 + (y + 0.2) ** 2) / 0.008), "6E99DC")
    glow(np.exp(-((x - 0.1) ** 2 + (y - 0.1) ** 2) / 0.004), "603E88")
    glow(np.exp(-((x - 0.28) ** 2 + (y - 0.42) ** 2) / 0.012), "20273E")
    glow(np.exp(-(((y + 0.35 * x + 0.44) / 0.28) ** 2)) * 0.4, "1E222D")
    a[:128, 128:] = lens
    a[128:, 128:] = lens
    dds(a, path, 4)


def wallpaper(style, path):
    # original folded-light wallpaper generated at the aspect ratio of the rendered plane
    h, wid = 512, 256
    ss = 2
    y, x = np.indices((h * ss, wid * ss)) + 0.5
    y /= h * ss
    x /= wid * ss
    warm = col(tones[style][-1])
    dark = col("120A17") if style != 17 else col("040716")
    b = dark + (0.15 + 0.04 * np.cos(6 * y))[:, :, None] * warm

    def surface(x0, y0, rx, ry, angle, strength, cold):
        nonlocal b
        X, Y = x - x0, (y - y0) * 1.94
        u = (X * np.cos(angle) + Y * np.sin(angle)) / rx
        v = (Y * np.cos(angle) - X * np.sin(angle)) / ry
        d = np.hypot(u, v)
        t = np.arctan2(v, u)
        ring = np.exp(-(((d - 1) / 0.015) ** 2))
        light = 0.5 + 0.45 * np.sin(t * 2 + 0.6)
        a = np.clip((1 - d) * 120 + 1, 0, 1)
        clr = (
            dark
            + (0.045 + 0.91 * np.power(np.minimum(1, d), 4) * light)[:, :, None]
            * warm
            * strength
        )
        clr += (0.48 * np.exp(-(((d - 0.93) / 0.082) ** 2)) * light)[:, :, None] * cold
        b = b * (1 - a[:, :, None]) + clr * a[:, :, None]
        b += ring[:, :, None] * (0.27 * light[:, :, None] + 0.025) * cold

    surface(
        0.12,
        0.32,
        0.5,
        0.92,
        0.72,
        1.08,
        col("FFA69D") if style != 17 else col("AEC7FF"),
    )
    surface(
        0.86,
        0.61,
        0.43,
        0.98,
        0.69,
        1.14,
        col("ECA6BD") if style != 17 else col("E8EDFF"),
    )
    surface(
        0.71,
        0.75,
        0.30,
        0.83,
        0.68,
        0.98,
        col("F6BCB4") if style != 17 else col("C0D4FF"),
    )
    mask = logo_mask(
        h * ss,
        wid * ss,
        0.50 * wid * ss,
        0.48 * h * ss,
        0.23 * wid * ss,
        0.116 * h * ss,
    )
    b = b * (1 - mask) + mask * col("F3EBEA")
    b = b.reshape(h, ss, wid, ss, 3).mean(axis=(1, 3))
    dds(b, path, 5)
