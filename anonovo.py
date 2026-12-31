"""Visual de Ano Novo do @monprices: selo 2027, fogos e confete roxos.

Ativo somente de 2026-12-31 00:00 ate 2027-01-01 23:59 (America/Fortaleza), decidido pelo relogio
na hora de renderizar. A partir de 2027-01-02 00:00 o card volta ao normal sozinho.

Teste (nao usado pelo robo):
  MONPRICES_TEMA=anonovo -> forca o visual de Ano Novo
  MONPRICES_TEMA=normal  -> forca o card normal
  MONPRICES_DATA=AAAA-MM-DD -> simula a data (Fortaleza)
"""
import datetime, math, os, random
from PIL import Image, ImageDraw, ImageFilter
from brand import rgba, WHITE, LAV, PURPLE, PINK, hanken

try:
    from zoneinfo import ZoneInfo
    FORTALEZA = ZoneInfo("America/Fortaleza")
except Exception:
    FORTALEZA = datetime.timezone(datetime.timedelta(hours=-3), "America/Fortaleza")

W, H = 1200, 675
FIRST_DAY = datetime.date(2026, 12, 31)
LAST_DAY = datetime.date(2027, 1, 1)
LIGHT = (160, 142, 255)
SOFT_PINK = (255, 142, 228)


def new_year_active(now=None):
    tema = os.environ.get("MONPRICES_TEMA", "").strip().lower()
    if tema in ("anonovo", "newyear"):
        return True
    if tema in ("natal", "christmas", "1", "on", "normal", "0", "off"):
        return False
    sim = os.environ.get("MONPRICES_DATA", "").strip()
    if sim:
        day = datetime.date.fromisoformat(sim)
    else:
        now = now or datetime.datetime.now(datetime.timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=datetime.timezone.utc)
        day = now.astimezone(FORTALEZA).date()
    return FIRST_DAY <= day <= LAST_DAY


def overlaps(a, b, pad=0):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] + pad < b[1] or b[3] + pad < a[1])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def rounded_line(d, pts, fill, width):
    d.line(pts, fill=fill, width=max(1, int(round(width))), joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x-r, y-r, x+r, y+r), fill=fill)


def firework(d, cx, cy, R, color, s=1, seed=1, rays=28, strength=255, weight=1.0):
    """Elegant firework: tapered radial trails, bright tips and a smaller inner burst."""
    rnd = random.Random(seed)
    P = lambda x, y: (x*s, y*s)
    phase = rnd.uniform(0, math.tau)
    for i in range(rays):
        a = phase + math.tau * i / rays + rnd.uniform(-0.035, 0.035)
        rr = R * (rnd.uniform(0.88, 1.0) if i % 2 == 0 else rnd.uniform(0.70, 0.85))
        inner = R * rnd.uniform(0.25, 0.40)

        def pt(t):
            # slight downward droop at the outer end
            return (cx + math.cos(a)*t, cy + math.sin(a)*t + R*0.07*(t/R)**2)

        steps = 9
        for k in range(steps):
            t0 = inner + (rr*.88-inner)*k/steps
            t1 = inner + (rr*.88-inner)*(k+1)/steps
            f = (k+1)/steps
            col = mix(PURPLE, color, f)
            alpha = int(strength*(0.12 + 0.88*f))
            d.line([P(*pt(t0)), P(*pt(t1))], fill=col+(alpha,), width=max(1, int(round(R*0.018*weight*(0.45+0.55*f)*s))))
        x, y = pt(rr)
        dot_r = R*(0.022 if i % 2 == 0 else 0.014)*weight
        d.ellipse([(x-dot_r)*s, (y-dot_r)*s, (x+dot_r)*s, (y+dot_r)*s], fill=mix(color, WHITE, .35)+(strength,))

    for i in range(max(8, rays//2)):
        a = phase + math.tau * i / max(8, rays//2) + .08
        r0, r1 = R*.10, R*.25
        col = mix(color, LAV, .5)
        d.line([P(cx+math.cos(a)*r0, cy+math.sin(a)*r0), P(cx+math.cos(a)*r1, cy+math.sin(a)*r1)],
               fill=col+(int(strength*.75),), width=max(1, int(round(R*.014*weight*s))))


def sparkle(d, x, y, r, color, s=1, alpha=255):
    k = r*.22
    pts = [(x,y-r),(x+k,y-k),(x+r,y),(x+k,y+k),(x,y+r),(x-k,y+k),(x-r,y),(x-k,y-k)]
    d.polygon([(a*s,b*s) for a,b in pts], fill=tuple(color)+(int(alpha),))


def confetti(d, x, y, size, angle, color, s=1, alpha=230, kind=0):
    ca, sa = math.cos(angle), math.sin(angle)
    def tr(a, b):
        return ((x + a*ca - b*sa)*s, (y + a*sa + b*ca)*s)
    if kind == 0:
        l, w = size, size*.38
        pts = [tr(-l,-w*.6),tr(l,-w),tr(l*.85,w),tr(-l*.8,w*.7)]
        d.polygon(pts, fill=tuple(color)+(int(alpha),))
    elif kind == 1:
        pts = []
        for k in range(13):
            t = k/12
            pts.append(tr((t-.5)*size*2.8, math.sin(t*math.tau)*size*.48))
        d.line(pts, fill=tuple(color)+(int(alpha),), width=max(1,int(round(size*.34*s))), joint="curve")
    else:
        r = size*.36
        d.ellipse([(x-r)*s,(y-r)*s,(x+r)*s,(y+r)*s], fill=tuple(color)+(int(alpha),))


def add_glow(img, layer, radius=8, strength=.8):
    glow = layer.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1:
        glow.putalpha(glow.getchannel("A").point(lambda v: int(v*strength)))
    img.alpha_composite(glow)
    img.alpha_composite(layer)


def apply_new_year(img, price_box, label_boxes=(), chart_path=()):
    """img: card normal RGBA 1200x675. Decora apenas areas livres, sem cobrir preco ou grafico."""
    img = img.convert("RGBA")
    S = 2
    layer = Image.new("RGBA", (W*S, H*S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Mede a posicao do selo no cabecalho, a esquerda de "MON/USD · LIVE".
    from brand import mono
    measure = ImageDraw.Draw(img)
    live_left = W - 72 - measure.textlength("MON/USD · LIVE", font=mono(20, 500))
    f = hanken(22*S, 600)
    fy = hanken(23*S, 700)
    text = "happy new year"
    tw = measure.textlength(text, font=hanken(22, 600))
    yw = measure.textlength("2027", font=hanken(23, 700))
    bw = 20 + 18 + 12 + tw + 16 + 1 + 16 + yw + 20
    x1 = live_left - 28
    x0 = x1 - bw
    y0, y1 = 53, 97

    protected = [
        (58, 36, 400, 112),                         # logo e wordmark
        (live_left-12, 48, W-55, 102),              # MON/USD · LIVE
        (60, 146, 290, 187),                        # MONAD · MON
        price_box,
        (60, 362, 430, 438),                        # variacao 24h
        (0, 590, W, H),                             # rodape
    ]
    protected += list(label_boxes)

    def free(b, pad=10):
        if b[0] < 8 or b[1] < 8 or b[2] > W-8 or b[3] > H-8:
            return False
        if any(overlaps(b, p, pad) for p in protected):
            return False
        for x, y in chart_path:
            if b[0]-16 <= x <= b[2]+16 and b[1]-16 <= y <= b[3]+16:
                return False
        return True

    used = [(x0, y0, x1, y1)]

    # Fogos a direita do preco; se o preco for mais largo, reduz ou omite.
    right = price_box[2]
    avail = (W - 52) - (right + 30)
    if avail >= 70:
        cx = (right + 30 + W - 52) / 2
        R = min(100, avail / 2)
        candidates = [
            (cx+8, 235, R, LAV, 3, 28),
            (cx-R*.45, 235+R*1.45, R*.46, SOFT_PINK, 7, 18),
        ]
    else:
        candidates = []
    # Fogo menor logo acima da area do grafico, a direita da variacao.
    candidates.append((1110, 75, 0, LIGHT, 2, 12))

    placed_fw = []
    for cx, cy, R, col, seed, n in candidates:
        if R <= 0:
            continue
        if seed == 7:
            cx = min(W-30-R, cx)
        b = (cx-R-4, cy-R-4, cx+R+4, cy+R*.12+R+4)
        if free(b, 6) and not any(overlaps(b, p, 4) for p in used):
            firework(d, cx, cy, R, col, s=S, seed=seed, rays=n, weight=1.35)
            used.append(b)
            placed_fw.append(b)

    # Se nenhum fogo coube ao lado do preco, usa a faixa livre entre o preco e o grafico.
    if not placed_fw:
        for cx, cy, R in [(1080, 385, 42), (760, 385, 36), (600, 166, 30)]:
            b = (cx-R, cy-R, cx+R, cy+R*1.12)
            if free(b, 6):
                firework(d, cx, cy, R, LAV, s=S, seed=5, rays=20, weight=1.35)
                used.append(b)
                break

    rnd = random.Random(2027)
    colors = [PURPLE, LIGHT, LAV, PURPLE, LIGHT, SOFT_PINK]
    regions = [
        # x0,y0,x1,y1,count
        (410, 20, max(420, x0-20), 113, 5),
        (x0, 10, 1125, 40, 3),
        (300, 143, 1130, 195, 9),
        (price_box[2]+25, 200, 1175, 415, 12),
        (450, 355, 1160, 417, 10),
        (15, 20, 52, 575, 12),
        (1148, 20, 1185, 575, 12),
    ]
    for ax, ay, bx, by, count in regions:
        if bx <= ax:
            continue
        n = 0
        for _ in range(count*30):
            if n >= count:
                break
            x, y = rnd.uniform(ax, bx), rnd.uniform(ay, by)
            size = rnd.uniform(3.2, 6.2)
            ext = size*1.7
            b = (x-ext, y-ext, x+ext, y+ext)
            if not free(b, 8) or any(overlaps(b, p, 10) for p in used):
                continue
            col = rnd.choice(colors)
            if rnd.random() < .18:
                sparkle(d, x, y, size*1.3, LAV, s=S, alpha=rnd.randint(170, 235))
            else:
                confetti(d, x, y, size, rnd.uniform(0, math.pi), col, s=S,
                         alpha=rnd.randint(150, 235), kind=rnd.choice([0,0,0,1,2]))
            used.append(b)
            n += 1

    small = layer.resize((W, H), Image.LANCZOS)
    add_glow(img, small, radius=5, strength=.55)

    badge = Image.new("RGBA", (W*S, H*S), (0,0,0,0))
    bd = ImageDraw.Draw(badge)
    bd.rounded_rectangle([x0*S,y0*S,x1*S,y1*S], radius=22*S,
                         fill=PURPLE+(255,), outline=(160,142,255,255), width=S)
    cx = x0+20+9
    sparkle(bd, cx, 75, 10, WHITE, s=S)
    tx = cx+9+12
    bd.text((tx*S,75*S), text, font=f, fill=WHITE+(255,), anchor="lm")
    tx += tw+16
    bd.line([(tx*S,64*S),(tx*S,86*S)], fill=LAV+(150,), width=S)
    tx += 17
    bd.text((tx*S,75*S), "2027", font=fy, fill=WHITE+(255,), anchor="lm")
    img.alpha_composite(badge.resize((W,H), Image.LANCZOS))
    return img
