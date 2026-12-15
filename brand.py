"""Visual language for @monprices (v2): dark editorial / ticker look, official Monad palette + official logomark.

Palette (Monad brand kit, monad.xyz/brand-and-media-kit):
  purple #6E54FF, lavender #DDD7FE, ink #0E091C, cyan #85E6FF, pink #FF8EE4, amber #FFAE45
Logomark: drawn from the official Logomark.svg path (assets/Logomark.svg), never redrawn.
"""
import json, math, os, re, time, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
PURPLE = (110, 84, 255)
LAV = (221, 215, 254)
INK = (14, 9, 28)
CYAN = (133, 230, 255)
PINK = (255, 142, 228)
AMBER = (255, 174, 69)
WHITE = (255, 255, 255)


# ---------- fonts ----------
def grotesk(size, wght=500):
    f = ImageFont.truetype(os.path.join(FONT_DIR, "SpaceGrotesk-VariableFont_wght.ttf"), size)
    f.set_variation_by_axes([wght])
    return f


def hanken(size, wght=600):
    """Hanken Grotesk - closest free (OFL) match to Monad's heading font Britti Sans (commercial, not in the kit)."""
    f = ImageFont.truetype(os.path.join(FONT_DIR, "HankenGrotesk-VariableFont_wght.ttf"), size)
    f.set_variation_by_axes([wght])
    return f


def mono(size, wght=400):
    f = ImageFont.truetype(os.path.join(FONT_DIR, "RobotoMono-VariableFont_wght.ttf"), size)
    f.set_variation_by_axes([wght])
    return f


def rgba(c, a=255):
    return tuple(c) + (int(a),)


# ---------- official logomark ----------
def _parse_path(d):
    toks = re.findall(r"[MCLHVZmclhvz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    subs, cur, i, pos = [], None, 0, (0, 0)
    cmd = None
    while i < len(toks):
        t = toks[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                if cur:
                    subs.append(cur)
                cur = None
            continue
        if cmd == "M":
            if cur:
                subs.append(cur)
            pos = (float(toks[i]), float(toks[i + 1])); i += 2
            cur = [pos]
            cmd = "L"
        elif cmd == "L":
            pos = (float(toks[i]), float(toks[i + 1])); i += 2
            cur.append(pos)
        elif cmd == "C":
            p1 = (float(toks[i]), float(toks[i + 1])); p2 = (float(toks[i + 2]), float(toks[i + 3])); p3 = (float(toks[i + 4]), float(toks[i + 5])); i += 6
            p0 = pos
            for k in range(1, 41):
                t_ = k / 40
                u = 1 - t_
                cur.append((u**3 * p0[0] + 3 * u * u * t_ * p1[0] + 3 * u * t_ * t_ * p2[0] + t_**3 * p3[0],
                            u**3 * p0[1] + 3 * u * u * t_ * p1[1] + 3 * u * t_ * t_ * p2[1] + t_**3 * p3[1]))
            pos = p3
        else:
            raise ValueError("unsupported path command " + str(cmd))
    if cur:
        subs.append(cur)
    return subs


_MARK = None


def _mark_geometry():
    global _MARK
    if _MARK is None:
        svg = open(os.path.join(HERE, "assets", "Logomark.svg")).read()
        d = re.search(r' d="([^"]+)"', svg).group(1)
        vb = [float(x) for x in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
        _MARK = (_parse_path(d), vb[2], vb[3])
    return _MARK


def logomark(height, color=PURPLE):
    """Official Monad logomark (even-odd path from the brand kit SVG) as an RGBA image of the given height."""
    subs, vw, vh = _mark_geometry()
    S = 4
    sc = height * S / vh
    W, H = int(round(vw * sc)), int(round(vh * sc))
    mask = Image.new("L", (W, H), 0)
    for sub in subs:  # even-odd: XOR every sub-path
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon([(x * sc, y * sc) for x, y in sub], fill=255)
        mask = ImageChops.difference(mask, m)
    mask = mask.resize((int(round(vw * height / vh)), height), Image.LANCZOS)
    out = Image.new("RGBA", mask.size, rgba(color, 0))
    out.paste(Image.new("RGBA", mask.size, rgba(color)), (0, 0), mask)
    return out


# ---------- data ----------
CHART_SOURCE = "coingecko"


def fetch_chart(days, cache_name):
    """History: Pyth Benchmarks first, CoinGecko market_chart as fallback. Sets CHART_SOURCE. Never synthetic."""
    global CHART_SOURCE
    pts = fetch_pyth_history(days)
    if pts:
        CHART_SOURCE = "pyth"
        return pts
    CHART_SOURCE = "coingecko"
    return _fetch_chart_cg(days, cache_name)


def _fetch_chart_cg(days, cache_name):
    """Real price history from CoinGecko market_chart; falls back to the last cached real response (never synthetic)."""
    url = "https://api.coingecko.com/api/v3/coins/monad/market_chart?vs_currency=usd&days=%s" % days
    req = urllib.request.Request(url, headers={"accept": "application/json", "user-agent": "monprices-bot/2.0"})
    key = os.environ.get("COINGECKO_DEMO_KEY")
    if key:
        req.add_header("x-cg-demo-api-key", key)
    cache = os.path.join(HERE, ".cache_" + cache_name + ".json")
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                pts = json.load(r)["prices"]
            json.dump(pts, open(cache, "w"))
            return [(t / 1000.0, p) for t, p in pts]
        except Exception:
            time.sleep(2 + 3 * i)
    try:
        return [(t / 1000.0, p) for t, p in json.load(open(cache))]
    except Exception:
        return None



# ---------- Pyth Network ----------
PYTH_FEED_ID = "31491744e2dbf6df7fcf4ac0820d18a609b49076d45066d3568424e62f686cd1"   # Crypto.MON/USD = MONAD / US DOLLAR
PYTH_SYMBOL = "Crypto.MON/USD"
HERMES = "https://hermes.pyth.network"
PYTH_CORE_MONAD = "0x2880aB155794e7179c9eE2e38200202908C17B43"   # Pyth Core contract on Monad mainnet (docs.pyth.network contract addresses)
MONAD_RPC = "https://rpc.monad.xyz"
MAX_AGE = int(os.environ.get("PYTH_MAX_AGE", "600"))            # seconds; older publish_time is rejected


def _get_json(url, headers=None, data=None, timeout=20):
    h = {"accept": "application/json", "user-agent": "monprices-bot/3.0"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _hermes_latest():
    key = os.environ.get("PYTH_API_KEY")
    if not key:
        raise RuntimeError("PYTH_API_KEY not set (Hermes requires an API key since the Aug 2026 Pyth Core upgrade)")
    d = _get_json(HERMES + "/v2/updates/price/latest?ids[]=" + PYTH_FEED_ID + "&parsed=true",
                  headers={"Authorization": "Bearer " + key})
    p = d["parsed"][0]["price"]
    return int(p["price"]) * 10 ** int(p["expo"]), int(p["publish_time"]), "hermes"


def _onchain_latest():
    """Read the same Pyth feed from the Pyth Core contract on Monad mainnet (public read, no key). getPriceUnsafe(bytes32)."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": PYTH_CORE_MONAD, "data": "0x96834ad3" + PYTH_FEED_ID}, "latest"]}).encode()
    res = _get_json(MONAD_RPC, headers={"content-type": "application/json"}, data=body)["result"]
    w = [int(res[2 + 64 * i: 2 + 64 * (i + 1)], 16) for i in range(4)]
    price = w[0] - (1 << 256) if w[0] >= (1 << 255) else w[0]
    expo = w[2] - (1 << 256) if w[2] >= (1 << 255) else w[2]
    return price * 10 ** expo, w[3], "onchain"


def fetch_pyth_price():
    """Live MON/USD from Pyth. Returns (price, publish_time, via). Raises if unavailable, stale or non-positive."""
    errs = []
    for fn in (_hermes_latest, _onchain_latest):
        try:
            price, ts, via = fn()
            age = time.time() - ts
            if not price > 0:
                raise RuntimeError("non-positive price")
            if age > MAX_AGE or age < -120:
                raise RuntimeError("stale publish_time (%d s old)" % age)
            return price, ts, via
        except Exception as e:
            errs.append("%s: %s" % (fn.__name__, e))
    raise RuntimeError("; ".join(errs))


def fetch_pyth_history(days):
    """Pyth Benchmarks (TradingView shim) close prices. Returns list of (t, price) or None."""
    now = int(time.time())
    res = 5 if days <= 1 else (60 if days <= 7 else 240)
    url = ("https://benchmarks.pyth.network/v1/shims/tradingview/history?symbol=%s&resolution=%s&from=%d&to=%d"
           % (urllib.request.quote(PYTH_SYMBOL), res, now - int(days * 86400), now))
    h = {}
    if os.environ.get("PYTH_API_KEY"):
        h["Authorization"] = "Bearer " + os.environ["PYTH_API_KEY"]
    try:
        d = _get_json(url, headers=h)
        if d.get("s") == "ok" and d.get("t"):
            return list(zip([float(t) for t in d["t"]], [float(c) for c in d["c"]]))
    except Exception:
        pass
    return None


# ---------- drawing ----------
def vgrad(w, h, top, bottom):
    g = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(g)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(4)))
    return g


def backdrop(w, h, glow=((0.82, 1.05), 0.75), glow2=((0.05, -0.1), 0.5)):
    """Ink background with soft purple light pools (no grid, no pattern)."""
    img = Image.new("RGBA", (w, h), rgba(INK))
    for (cx, cy), rad in (glow, glow2):
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        R = int(max(w, h) * rad)
        ImageDraw.Draw(layer).ellipse([cx * w - R, cy * h - R, cx * w + R, cy * h + R], fill=rgba(PURPLE, 85))
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(R * 0.55)))
    return img


def line_chart(img, pts, box, line_color=CYAN, fill_top=(110, 84, 255, 150), width=4, ss=3, y_pad=0.12, fade_left=0.0, glow=True):
    """Smooth area chart of real points inside box=(x0,y0,x1,y1). Returns (end_xy, hi_xy, lo_xy, pmin, pmax)."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    ts = [p[0] for p in pts]; ps = [p[1] for p in pts]
    pmin, pmax = min(ps), max(ps)
    span = (pmax - pmin) or 1e-12
    def xy(t, p):
        return ((t - ts[0]) / (ts[-1] - ts[0]) * bw, (1 - ((p - pmin) / span * (1 - 2 * y_pad) + y_pad)) * bh)
    path = [xy(t, p) for t, p in pts]
    # light smoothing (moving average) so 5-min noise reads as a clean line, extremes kept from raw data
    k = max(1, len(path) // 90)
    sm = []
    for i in range(len(path)):
        a, b = max(0, i - k), min(len(path), i + k + 1)
        sm.append((path[i][0], sum(q[1] for q in path[a:b]) / (b - a)))
    sm[0] = (path[0][0], sm[0][1]); sm[-1] = (path[-1][0], path[-1][1])
    W, H = int(bw) , int(bh)
    big = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    mask = Image.new("L", (W * ss, H * ss), 0)
    poly = [(x * ss, y * ss) for x, y in sm] + [(W * ss, H * ss), (0, H * ss)]
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    fill = vgrad(W * ss, H * ss, fill_top, (fill_top[0], fill_top[1], fill_top[2], 0))
    big.paste(fill, (0, 0), mask)
    d = ImageDraw.Draw(big)
    d.line([(x * ss, y * ss) for x, y in sm], fill=rgba(line_color), width=width * ss, joint="curve")
    r = width * ss / 2
    for x, y in (sm[0], sm[-1]):
        d.ellipse([x * ss - r, y * ss - r, x * ss + r, y * ss + r], fill=rgba(line_color))
    ch = big.resize((W, H), Image.LANCZOS)
    if fade_left > 0:
        fm = Image.new("L", (W, H), 255)
        fd = ImageDraw.Draw(fm)
        n = int(W * fade_left)
        for x in range(n):
            fd.line([(x, 0), (x, H)], fill=int(255 * (x / n) ** 1.5))
        ch.putalpha(ImageChops.multiply(ch.split()[3], fm))
    if glow:
        gl = ch.filter(ImageFilter.GaussianBlur(10))
        img.alpha_composite(gl, (x0, y0))
    img.alpha_composite(ch, (x0, y0))
    end = (x0 + sm[-1][0], y0 + sm[-1][1])
    ihi = max(range(len(pts)), key=lambda i: ps[i]); ilo = min(range(len(pts)), key=lambda i: ps[i])
    hi = (x0 + path[ihi][0], y0 + path[ihi][1]); lo = (x0 + path[ilo][0], y0 + path[ilo][1])
    line_chart.last_path = [(x0 + x, y0 + y) for x, y in sm]   # drawn (smoothed) line, canvas coords
    return end, hi, lo, pmin, pmax


def dot(img, xy, r, color, halo=True):
    if halo:
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([xy[0] - r * 3, xy[1] - r * 3, xy[0] + r * 3, xy[1] + r * 3], fill=rgba(color, 110))
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(r * 1.4)))
    d = ImageDraw.Draw(img)
    d.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=rgba(color))
    d.ellipse([xy[0] - r * .45, xy[1] - r * .45, xy[0] + r * .45, xy[1] + r * .45], fill=rgba(INK))


def glow_paste(img, sprite, xy, radius=24, alpha=0.55):
    a = sprite.split()[3].point(lambda v: int(v * alpha))
    g = Image.new("RGBA", sprite.size, rgba(PURPLE, 0)); g.putalpha(a)
    pad = radius * 3
    canvas = Image.new("RGBA", (sprite.width + pad * 2, sprite.height + pad * 2), (0, 0, 0, 0))
    canvas.alpha_composite(g, (pad, pad))
    img.alpha_composite(canvas.filter(ImageFilter.GaussianBlur(radius)), (int(xy[0] - pad), int(xy[1] - pad)))
    img.alpha_composite(sprite, (int(xy[0]), int(xy[1])))


def wordmark(img, x, y_mid, size, color=WHITE, slash=PURPLE):
    """Custom 'mon prices' lockup: lowercase Hanken Grotesk, "mon prices" with a word space. Returns right edge x; slash centre is stored in wordmark.slash_center."""
    d = ImageDraw.Draw(img)
    f = hanken(size, 600)
    parts = [("mon", color), (" ", color), ("prices", color)]
    slash_c = None
    x_start = x
    for txt, col in parts:
        if txt == "/":
            slash_c = x + d.textlength(txt, font=f) / 2
        d.text((x, y_mid), txt, font=f, fill=rgba(col), anchor="lm")
        x += d.textlength(txt, font=f) - (size * 0.02)
    # visible ink bounds from rendered pixels of the wordmark alone (tighter than textbbox)
    g = Image.new("L", img.size, 0)
    gd = ImageDraw.Draw(g)
    xx = x_start
    for txt, col in parts:
        gd.text((xx, y_mid), txt, font=f, fill=255, anchor="lm")
        xx += gd.textlength(txt, font=f) - (size * 0.02)
    px = g.load()
    cols = [cx for cx in range(g.width) if any(px[cx, cy] > 40 for cy in range(g.height))]
    wordmark.ink_left, wordmark.ink_right = cols[0], cols[-1] + 1
    wordmark.slash_center = slash_c
    return x
