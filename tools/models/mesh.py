"""Original, parameterized phone hardware. Millimetres in construction space."""

from collections import defaultdict
from math import cos, pi, sin

import numpy as np
from materials import badge

planes = {
    "back": np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]]),
    "front": np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]),
    "left": np.array([[0, -1.0, 0], [0, 0, 1.0], [-1.0, 0, 0]]),
    "right": np.array([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]]),
    "base": np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]]),
}


def swatch(n):
    return (((n % 4) + 0.5) / 8, ((n // 4) + 0.5) / 4)


def outline(W, H, r, s):
    r = min(W / 2, H / 2, r)
    path = []
    for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(s + 1):
            a = pi * 0.5 * (i + j / s)
            dx, dy = cos(a), sin(a)
            q = np.array([(W / 2 - r) * x + r * dx, (H / 2 - r) * y + r * dy])
            if path and np.linalg.norm(q - path[-1][0]) < 1e-6:
                continue
            path.append((q, np.array((dx, dy))))
    if np.linalg.norm(path[-1][0] - path[0][0]) < 1e-6:
        path.pop()
    return path


def triangulate(p):
    def area(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    ids = list(range(len(p)))
    if sum(area([0, 0], p[i - 1], p[i]) for i in ids) < 0:
        ids.reverse()
    while len(ids) > 2:
        for i, k in enumerate(ids):
            h, l = ids[i - 1], ids[(i + 1) % len(ids)]
            a, b, c = p[h], p[k], p[l]
            if area(a, b, c) < 1.0e-10:
                continue
            if any(
                min(area(a, b, p[j]), area(b, c, p[j]), area(c, a, p[j])) >= -1.0e-11
                for j in ids
                if j not in (h, k, l)
            ):
                continue
            yield h, k, l
            ids.pop(i)
            break
        else:
            raise ValueError("bad outline")


class Part:
    def __init__(self):
        self.v = []
        self.f = []

    def add(self, v, n, uv):
        self.v.append([*v, *n, *uv])
        return len(self.v) - 1

    def face(self, a, b, c):
        self.f.append((a, b, c))


class Build:
    def __init__(self, style, detail=False):
        self.parts = defaultdict(Part)
        self.style = style
        self.detail = detail

    def flat(self, face, center, W, H, r, depth, c, material="satin", steps=4, uv=None):
        axis = planes[face]
        geom = self.parts[material]

        def point(x, y):
            pos = (x + center[0], y + center[1], depth) @ axis
            st = (
                swatch(c)
                if uv is None
                else (uv[0] + x / W * uv[2], uv[1] - y / H * uv[3])
            )
            return geom.add(pos, axis[2], st)

        if r == 0.0:
            a, b, d, e = [
                point(W * x, H * y)
                for x, y in ((0.5, 0.5), (-0.5, 0.5), (-0.5, -0.5), (0.5, -0.5))
            ]
            geom.face(a, b, d)
            geom.face(d, e, a)
            return
        loop = [point(*xy) for xy, _ in outline(W, H, r, steps)]
        q = point(0, 0)
        for i, k in enumerate(loop):
            geom.face(q, loop[i - 1], k)

    def mark(self, x, z, d, c, size):
        g = self.parts["polish"]
        for poly in badge():
            a = len(g.v)
            for dx, dz in poly * size:
                g.add((-(dx + x), d, z + dz), (0, 1, 0), swatch(c))
            for i, j, k in triangulate(poly):
                g.face(a + i, a + j, a + k)

    def side(self, face, center, W, H, r, rings, steps=4, material="satin"):
        axis = planes[face]
        geom = self.parts[material]
        last = None
        for depth, inset, nz, c in rings:
            loop = []
            for xy, n in outline(W - 2 * inset, H - 2 * inset, r - inset, steps):
                pos = (*np.add(xy, center), depth) @ axis
                normal = (*((1.0 - nz * nz) ** 0.5 * n), nz) @ axis
                loop.append(geom.add(pos, normal, swatch(c)))
            if last:
                assert len(last) == len(loop)
                for i, k in enumerate(loop):
                    h = last[i - 1]
                    j = last[i]
                    l = loop[i - 1]
                    geom.face(h, j, k)
                    geom.face(k, l, h)
            last = loop

    def raised(
        self,
        face,
        center,
        W,
        H,
        r,
        low,
        high,
        c,
        trim,
        bevel=0.32,
        steps=4,
        material="satin",
        shine=None,
    ):
        b = min(bevel, (high - low) * 0.8, r * 0.8)
        self.side(
            face,
            center,
            W,
            H,
            r,
            [
                (low, 0.0, 0.0, trim),
                (high - b, 0.0, 0.20, trim),
                (high, b, 0.95, trim if shine is None else shine),
            ],
            steps,
            material,
        )
        self.flat(face, center, W - 2 * b, H - 2 * b, r - b, high, c, material, steps)

    def disk(self, xy, d, diam, c, mat="polish", steps=4):
        self.flat("back", xy, diam, diam, diam * 0.5, d, c, mat, steps)

    def lens(self, x, y, r, d):
        steps = 8 if self.detail else 6
        center = x, y
        self.disk(center, d + 0.065, r * 2 + 0.44, 5, "satin", steps)
        self.side(
            "back",
            center,
            r * 2,
            r * 2,
            r,
            [
                (d + 0.01, 0, 0, 0),
                (d + 1.23, 0.08, 0.08, 0),
                (d + 1.53, 0.39, 0.86, 3),
                (d + 1.53, 0.78, 0.96, 2),
            ],
            steps,
            "polish",
        )
        self.disk(center, d + 1.53, r * 2 - 1.55, 14, "polish", steps)
        self.flat(
            "back",
            center,
            r * 2 - 2.03,
            r * 2 - 2.03,
            r - 1.015,
            d + 1.65,
            14,
            "optics",
            steps,
            (0.75, 0.25, 116 / 256, 116 / 256),
        )

    def cameras(self, top, d):
        step = 6 if self.detail else 4
        if self.style == 15:
            self.raised(
                "back",
                (-16.15, top - 19.35),
                33.8,
                33.8,
                9.3,
                d - 0.1,
                d + 1.38,
                2,
                0,
                0.8,
                step,
                shine=2,
            )
            self.lens(-23.46, top - 12.14, 7.90, d + 1.38)
            self.lens(-9.18, top - 26.52, 7.90, d + 1.38)
            flash = (-8.26, top - 10.74)
            mic = (-24.32, top - 27.4)
            q = d + 1.42
        elif self.style == 17:
            self.raised(
                "back",
                (-23.6, top - 21.76),
                19.7,
                37.5,
                9.83,
                d - 0.1,
                d + 1.48,
                2,
                0,
                0.66,
                step,
                shine=3,
            )
            for y in (top - 12.98, top - 30.5):
                self.lens(-23.6, y, 8.29, d + 1.48)
            flash = (-7.4, top - 21.76)
            mic = (-23.6, top - 21.76)
            self.disk(mic, d + 1.63, 1.29, 14)
            mic = None
            q = d + 0.04
        else:
            c = 2 if self.style == 175 else 0
            self.raised(
                "back",
                (0, top - 24.65),
                68.55,
                44.1,
                10.5,
                d - 0.11,
                d + 1.95,
                c,
                2,
                1.41,
                step,
                shine=c,
            )
            r = 9.41 if self.style == 175 else 9.74
            for center in [
                (-22.5, top - 14.42),
                (-22.5, top - 34.93),
                (-4.55, top - 24.64),
            ]:
                self.lens(*center, r, d + 1.95)
            flash = (24.3, top - 13.45)
            mic = (24.3, top - 24.65)
            q = d + 1.98
            self.disk((24.3, top - 35.28), q + 0.09, 8.65, 5)
            self.disk((24.3, top - 35.28), q + 0.17, 8.14, 7)
            self.disk((24.3, top - 35.28), q + 0.25, 6.83, 6)
        self.disk(flash, q + 0.12, 7.35, 5)
        self.disk(flash, q + 0.18, 6.88, 12)
        self.disk(flash, q + 0.25, 6.20, 11)
        self.disk(flash, q + 0.32, 4.35, 10)
        if mic is not None:
            self.disk(mic, q + 0.07, 2.1, 5, steps=3)
            self.disk(mic, q + 0.14, 1.6, 6, steps=3)

    def distant(self):
        # Low-detail prop. Keep only the silhouette, lenses and a live screen.
        back = 4.65 if self.style in (15, 17) else 5.16
        self.side("back", (0, 0), 73, 142, 11, [(-2.70, 0, 0, 0), (back, 0, 0, 0)], 2)
        self.flat("back", (0, 0), 73, 142, 11, back, 1, steps=2)
        if self.style == 15:
            self.flat("back", (-16.15, 51.65), 33.8, 33.8, 9.3, back + 0.3, 2, steps=2)
            lenses = [(-23.46, 58.86), (-9.18, 44.48)]
            flash = (-8.26, 60.26)
            dia = 15.8
        elif self.style == 17:
            self.flat("back", (-23.6, 49.2), 19.7, 37.5, 9.82, back + 0.3, 2, steps=2)
            lenses = [(-23.6, 58), (-23.6, 40.5)]
            flash = (-7.4, 49)
            dia = 15.8
        else:
            self.flat(
                "back",
                (0, 46.35),
                68.55,
                44.1,
                10.5,
                back + 0.3,
                2 if self.style == 175 else 0,
                steps=2,
            )
            lenses = [(-22.5, 56.58), (-22.5, 36.07), (-4.55, 46.36)]
            flash = (24.3, 57.55)
            dia = 17.8 if self.style == 175 else 18.35
        for c in lenses:
            self.disk(c, back + 0.65, dia, 6, "satin", 2)
        self.disk(flash, back + 0.63, 6.6, 11, "satin", 1)
        self.flat("front", (0, 0), 73, 142, 11, 2.7, 0, steps=2)
        self.flat("front", (0, 0), 70.5, 139.5, 9.75, 2.81, 6, steps=2)
        self.flat(
            "front",
            (0, -1.2),
            68.14,
            115.5,
            0,
            2.93,
            0,
            "screen",
            3,
            (0.5, 0.5, 0.999, 0.999),
        )
        return self.parts

    def make(self, live):
        W, H, R = 73.0, 142.0, 11.1
        front = 3.0
        back = 5.16 if self.style in (175, 185) else 4.65
        step = 8 if self.detail else 5
        self.side(
            "back",
            (0, 0),
            W,
            H,
            R,
            [
                (-front + 0.31, 0.83, -0.97, 3),
                (-front + 0.02 + 1.0, 0.04, -0.35, 0),
                (-front + 1.37, 0, 0, 0),
                (back - 0.98, 0, 0, 0),
                (back - 0.34, 0.34, 0.65, 0),
                (back, 0.98, 1.0, 3),
            ],
            step,
        )
        self.flat("back", (0, 0), W - 1.96, H - 1.96, R - 0.98, back, 0, steps=step)
        if self.style in (175, 185):
            b = 2.86 if self.style == 175 else 2.46
            self.flat(
                "back", (0, -23), W - 2 * b, 89.5, 9.34, back + 0.076, 5, steps=step
            )
            self.flat(
                "back",
                (0, -23),
                W - 2 * b - 0.56,
                88.94,
                9.1,
                back + 0.155,
                1,
                steps=step,
            )
            self.mark(0, -21, back + 0.245, 4, 18.3)
        else:
            self.flat(
                "back", (0, 0), W - 2.6, H - 2.6, R - 1.3, back + 0.11, 1, steps=step
            )
            self.mark(0, 1, back + 0.22, 4, 17.4)
        self.cameras(H / 2, back + 0.14)
        for face, z, L in [
            ("left", 39, 6.4),
            ("left", 24.0, 11.8),
            ("left", 9, 11.8),
            ("right", 17, 17.4),
        ]:
            self.raised(
                face,
                ((back - front) * (0.5 if face == "right" else -0.5), z),
                2.52,
                L,
                1.25,
                W / 2 - 0.08,
                W / 2 + 0.63,
                0,
                5,
                0.24,
                3,
                "polish",
                3,
            )
        if self.style != 15:
            self.flat("right", (0.91, -41), 4.4, 16.9, 2.18, W / 2 + 0.05, 5, steps=3)
            self.flat(
                "right", (0.91, -41), 3.7, 16.2, 1.84, W / 2 + 0.14, 2, "polish", 3
            )
        self.flat("base", (0, -0.96), 10.75, 3.8, 1.89, H / 2 + 0.075, 5, "satin", 4)
        self.flat("base", (0, -0.96), 10.0, 3.12, 1.55, H / 2 + 0.144, 6, "satin", 4)
        self.flat("base", (0, -0.96), 7.4, 0.74, 0.36, H / 2 + 0.22, 9, "satin", 3)
        for x in [-22, -19.5, -17, -14.5, 12, 14.5, 17, 19.5, 22]:
            self.flat("base", (x, -0.96), 1.52, 1.52, 0.76, H / 2 + 0.08, 6, "satin", 2)
        for face in ["right", "left"]:
            for z in [-52.0, 51.0]:
                self.flat(
                    face,
                    ((back - front) * (0.5 if face == "right" else -0.5), z),
                    back + front - 2.4,
                    1.05,
                    0,
                    W / 2 + 0.065,
                    5,
                )
        self.flat(
            "front",
            (0, 0),
            W - 1.66,
            H - 1.66,
            R - 0.83,
            front - 0.31,
            0,
            "satin",
            step,
        )
        self.flat(
            "front",
            (0, 0),
            W - 2.95,
            H - 2.95,
            R - 1.475,
            front - 0.26,
            6,
            "glass",
            step,
        )
        self.flat(
            "front",
            (0, 0),
            W - 3.78,
            H - 3.78,
            R - 1.89,
            front - 0.20,
            7,
            "glass",
            step,
        )
        if live:
            # World-space overlays use the original 68 x 100 mm viewport.
            if live == "npc":
                center, size, radius = (0.10, 4.97), (68.36, 100.1), 0
            else:
                center, size, radius = (0, -1.2), (68.14, 115.5), 1.85
            self.flat(
                "front",
                center,
                *size,
                radius,
                front - 0.07,
                0,
                "screen",
                3,
                (0.5, 0.5, 0.999, 0.999),
            )
        else:
            self.flat(
                "front",
                (0, 0),
                W - 4.9,
                H - 4.9,
                R - 2.45,
                front - 0.07,
                0,
                "screen",
                step,
                (0.5, 0.5, 0.999, 0.999),
            )
        island = 16.95 if self.style == 185 else 21.25
        self.flat(
            "front",
            (0, 62.76),
            island + 0.42,
            6.32,
            3.16,
            front + 0.03,
            8,
            "glass",
            step,
        )
        self.flat(
            "front", (0, 62.76), island, 5.92, 2.96, front + 0.125, 14, "glass", step
        )
        self.flat(
            "front",
            (island / 2 - 3.3, 62.76),
            3.45,
            3.45,
            1.725,
            front + 0.22,
            6,
            "optics",
            5,
            (0.75, 0.25, 116 / 256, 116 / 256),
        )
        self.flat("front", (0, -65.28), 22.2, 1.06, 0.53, front + 0.055, 12, "glass", 3)
        self.flat("front", (0, 69.37), 12.65, 0.57, 0.28, front - 0.01, 14, "satin", 3)
        return self.parts
