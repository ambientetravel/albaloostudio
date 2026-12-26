"""Locator maps: one small SVG per place, an orthographic globe drawn from real coastlines.

Coastlines are Natural Earth 1:50m (public domain) via tools/land-fine.json; positions are
in places.json. No text inside the file: an SVG used as <img> cannot see the page's fonts,
so the name of the place is set beside it in HTML.
"""
import json, math
from pathlib import Path

ROOT = Path(__file__).parent
W, H = 800, 600
_rings = None


def _load():
    global _rings
    if _rings is None:
        _rings = []
        for flat in json.loads((ROOT / "tools/land-fine.json").read_text()):
            v = []
            for i in range(0, len(flat), 2):
                lo, la = math.radians(flat[i] / 100), math.radians(flat[i + 1] / 100)
                v.append((math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo)))
            _rings.append(v)
    return _rings


def _clip(poly, pad=6):
    """Sutherland–Hodgman against the picture's own frame, so a file holds only what it shows."""
    for axis, lim, keep in ((0, -pad, 1), (0, W + pad, -1), (1, -pad, 1), (1, H + pad, -1)):
        out, n = [], len(poly)
        for i in range(n):
            a, b = poly[i - 1], poly[i]
            ina, inb = (a[axis] - lim) * keep >= 0, (b[axis] - lim) * keep >= 0
            if ina != inb:
                t = (lim - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            if inb:
                out.append(b)
        poly = out
        if not poly:
            return []
    return poly


def svg(lon: float, lat: float, zoom: float, mark: bool = True) -> str:
    S, cx, cy = 255 * zoom, W / 2, H / 2
    cl, sl, cp, sp = math.cos(math.radians(lon)), math.sin(math.radians(lon)), math.cos(math.radians(lat)), math.sin(math.radians(lat))

    def proj(x, y, z):
        x1, z1 = x * cl - z * sl, x * sl + z * cl
        return x1, y * cp - z1 * sp, y * sp + z1 * cp

    land, dots = [], ""
    if zoom < 2:
        # The whole globe is in view, and a filled coastline that runs behind it closes the wrong
        # way round. So: open coastlines on the near side, and land as dots, like the front page.
        for ring in _load():
            d, on, last = "", False, None
            for v in ring:
                x, y, z = proj(*v)
                q = (round(cx + S * x, 1), round(cy - S * y, 1))
                if z <= 0.02:
                    on = False
                    continue
                if on and abs(q[0] - last[0]) + abs(q[1] - last[1]) < 1.8:
                    continue
                d += ("L" if on else "M") + f"{q[0]:g} {q[1]:g}"
                on, last = True, q
            if d.count("L") > 2:
                land.append(d)
        flat = json.loads((ROOT / "static/data/land.json").read_text())["dots"]
        for i in range(0, len(flat), 2):
            lo, la = math.radians(flat[i] / 10), math.radians(flat[i + 1] / 10)
            x, y, z = proj(math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo))
            if z > .06:
                dots += f"M{cx + S * x:.0f} {cy - S * y:.0f}h0"
    else:
        for ring in _load():
            pts, seen = [], False
            for v in ring:
                x, y, z = proj(*v)
                if z > 0:
                    seen = True
                else:  # behind the globe: slide the point to the rim (outside this frame) so the shape closes
                    m = math.hypot(x, y) or 1e-9
                    x, y = x / m, y / m
                pts.append((cx + S * x, cy - S * y))
            pts = _clip(pts) if seen else []
            if len(pts) < 3:
                continue
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            if (max(xs) - min(xs)) * (max(ys) - min(ys)) < 5:
                continue
            d, last = "", None
            for x, y in pts:
                q = (round(x, 1), round(y, 1))
                if last is None or abs(q[0] - last[0]) + abs(q[1] - last[1]) >= 1.4:
                    d += ("M" if last is None else "L") + f"{q[0]:g} {q[1]:g}"
                    last = q
            land.append(d + "Z")
    grid, step = [], 30 if zoom < 2 else 10

    def arc(points):
        d, on = "", False
        for lo, la in points:
            la_r, lo_r = math.radians(la), math.radians(lo)
            x, y, z = proj(math.cos(la_r) * math.sin(lo_r), math.sin(la_r), math.cos(la_r) * math.cos(lo_r))
            X, Y = cx + S * x, cy - S * y
            if z > 0 and -60 < X < W + 60 and -60 < Y < H + 60:
                d += f"{'L' if on else 'M'}{X:.0f} {Y:.0f}"
                on = True
            else:
                on = False
        return d
    fine = 4 if zoom < 2 else 2
    for lo in range(-180, 180, step):
        grid.append(arc([(lo, la) for la in range(-80, 81, fine)]))
    for la in range(-80, 81, step):
        grid.append(arc([(lo, la) for lo in range(-180, 181, fine)]))
    dot = (f'<circle cx="{cx:g}" cy="{cy:g}" r="58" fill="url(#g)"/><circle cx="{cx:g}" cy="{cy:g}" r="15" fill="none" stroke="#ffe2b4" stroke-opacity=".75" stroke-width="1.4"/>'
           f'<circle cx="{cx:g}" cy="{cy:g}" r="5" fill="#ffe2b4"/>') if mark else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><defs>'
            f'<radialGradient id="s" gradientUnits="userSpaceOnUse" cx="{cx - min(S, 420) * .4:.0f}" cy="{cy - min(S, 420) * .5:.0f}" r="{min(S * 1.35, 760):.0f}"><stop offset="0" stop-color="#174558"/><stop offset=".5" stop-color="#0c2836"/><stop offset="1" stop-color="#06131c"/></radialGradient>'
            f'<radialGradient id="g"><stop offset="0" stop-color="#ffcd87" stop-opacity=".55"/><stop offset="1" stop-color="#ffcd87" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="c"><circle cx="{cx:g}" cy="{cy:g}" r="{S:g}"/></clipPath></defs><rect width="{W}" height="{H}" fill="#060b10"/>'
            f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#s)"/><path d="{"".join(grid)}" fill="none" stroke="#a0c8d2" stroke-opacity=".11"/>'
            f'<path d="{dots}" fill="none" stroke="#dcb987" stroke-opacity=".5" stroke-width="2.6" stroke-linecap="round"/>'
            f'<path d="{"".join(land)}" fill="{"none" if dots else "#dcb987"}" fill-opacity=".12" stroke="#dcb987" stroke-opacity=".7" stroke-width="1.1" stroke-linejoin="round"/></g>'
            f'<circle cx="{cx:g}" cy="{cy:g}" r="{S:g}" fill="none" stroke="#bedce1" stroke-opacity=".25"/>{dot}</svg>')
