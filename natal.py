"""Visual de Natal do @monprices: neve leve + gorro listrado original no logomark da Monad.

Usado só no período de Natal: até 2026-12-25 (data em America/Fortaleza, UTC-3), decidido pelo relógio
na hora de renderizar. A partir de 2026-12-26 o card volta ao normal sozinho.

Teste (não usado pelo robô):
  MONPRICES_TEMA=natal   -> força o visual de Natal
  MONPRICES_TEMA=normal  -> força o card normal
  MONPRICES_DATA=AAAA-MM-DD -> simula a data (Fortaleza)
"""
import datetime, math, os, random
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from brand import rgba, WHITE, LAV, logomark

SS = 4
W, H = 1200, 675
LAST_DAY = datetime.date(2026, 12, 25)
FORTALEZA = datetime.timezone(datetime.timedelta(hours=-3), "America/Fortaleza")


def christmas_active(now=None):
    tema = os.environ.get("MONPRICES_TEMA", "").strip().lower()
    if tema in ("natal", "christmas", "1", "on"):
        return True
    if tema in ("normal", "0", "off"):
        return False
    sim = os.environ.get("MONPRICES_DATA", "").strip()
    if sim:
        day = datetime.date.fromisoformat(sim)
    else:
        now = now or datetime.datetime.now(datetime.timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=datetime.timezone.utc)
        day = now.astimezone(FORTALEZA).date()
    return day <= LAST_DAY


# ---------------- gorro (desenho vetorial original) ----------------
def bez(p0, p1, p2, p3, n=40):
    out = []
    for k in range(n + 1):
        t = k / n; u = 1 - t
        out.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                    u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return out


STRIPE_COLOR = (168, 148, 255)


def draw_hat(style='stripes', body=(124, 99, 255), body_shade=(104, 80, 240),
             band=(200, 190, 255), band_shade=(176, 164, 246), pom=None):
    """Gorro de Natal original. Em pé, ponta caindo para a ESQUERDA.
    Retorna sprite RGBA (recorte justo) e a âncora (centro da borda inferior da faixa)."""
    pom = pom or band
    CW, CH = 420, 400
    img = Image.new('RGBA', (CW*SS, CH*SS), (0, 0, 0, 0))
    S = lambda pts: [(x*SS, y*SS) for x, y in pts]

    body_pts = []
    body_pts += bez((138, 262), (128, 190), (168, 96), (262, 78))
    body_pts += bez((262, 78), (330, 66), (352, 120), (338, 190))
    body_pts += bez((338, 190), (334, 220), (332, 244), (330, 262))
    body_pts += [(138, 262)]
    tail = []
    tail += bez((214, 104), (156, 104), (104, 136), (72, 196))
    tail += bez((72, 196), (60, 216), (56, 226), (66, 232))
    tail += bez((66, 232), (84, 236), (92, 214), (104, 200))
    tail += bez((104, 200), (126, 176), (146, 170), (176, 176))
    tail += bez((176, 176), (190, 152), (196, 132), (214, 104))

    mask = Image.new('L', img.size, 0)
    md = ImageDraw.Draw(mask)
    md.polygon(S(body_pts), fill=255)
    md.polygon(S(tail), fill=255)
    mask = mask.filter(ImageFilter.MaxFilter(3))

    grad = Image.new('RGBA', img.size)
    gd = ImageDraw.Draw(grad)
    for y in range(img.size[1]):
        t = y / img.size[1]
        c = tuple(int(body[i] + (body_shade[i] - body[i]) * t) for i in range(3))
        gd.line([(0, y), (img.size[0], y)], fill=c + (255,))
    img.paste(grad, (0, 0), mask)

    pm = Image.new('L', img.size, 0)
    pdd = ImageDraw.Draw(pm)
    ang = math.radians(28)
    nx, ny = math.cos(ang), math.sin(ang)
    period, thick = 30, 13
    big = int(CW * 1.6)
    for k in range(-30, 40):
        dx_, dy_ = -ny, nx
        p = k * period
        pts = [(p * nx + dx_ * t, p * ny + dy_ * t) for t in (-big, big)]
        p2 = p + thick
        pts += [(p2 * nx + dx_ * t, p2 * ny + dy_ * t) for t in (big, -big)]
        pdd.polygon(S(pts), fill=255)
    pm = ImageChops.multiply(pm, mask)
    img.paste(Image.new('RGBA', img.size, STRIPE_COLOR + (235,)), (0, 0), pm)

    band_mask = Image.new('L', img.size, 0)
    bd = ImageDraw.Draw(band_mask)
    bx0, by0, bx1, by1 = 118, 244, 350, 292
    bd.rounded_rectangle(S([(bx0, by0), (bx1, by1)]), radius=22*SS, fill=255)
    band_layer = Image.new('RGBA', img.size)
    bdd = ImageDraw.Draw(band_layer)
    for y in range(img.size[1]):
        t = min(1, max(0, (y/SS - by0) / (by1 - by0)))
        c = tuple(int(band[i] + (band_shade[i] - band[i]) * t) for i in range(3))
        bdd.line([(0, y), (img.size[0], y)], fill=c + (255,))
    img.paste(band_layer, (0, 0), band_mask)

    px, py, pr = 60, 236, 24
    ImageDraw.Draw(img).ellipse(S([(px-pr, py-pr), (px+pr, py+pr)]), fill=pom + (255,))

    out = img.resize((CW, CH), Image.LANCZOS)
    bb = out.getbbox()
    anchor = ((bx0 + bx1) / 2 - bb[0], by1 - bb[1])
    return out.crop(bb), anchor


def add_mark_on_band(h, anchor):
    mh = int(h.height * 0.20)
    mk = logomark(mh, color=(110, 84, 255))
    band_h = h.height * (48/222)
    cx = anchor[0] + h.width * 0.10
    cy = anchor[1] - band_h/2
    h = h.copy()
    h.alpha_composite(mk, (int(cx - mk.width/2), int(cy - mk.height/2)))
    return h


def hat_sprite(width=70, angle=-24):
    h, anchor = draw_hat('stripes')
    h = add_mark_on_band(h, anchor)
    k = width / h.width
    h = h.resize((round(h.width*k), round(h.height*k)), Image.LANCZOS)
    anchor = (anchor[0]*k, anchor[1]*k)
    if angle:
        W2, H2 = h.size
        big = Image.new('RGBA', (W2*3, H2*3), (0, 0, 0, 0))
        big.alpha_composite(h, (W2, H2))
        ax, ay = anchor[0] + W2, anchor[1] + H2
        rot = big.rotate(angle, resample=Image.BICUBIC, center=(ax, ay))
        bb = rot.getbbox()
        return rot.crop(bb), (ax - bb[0], ay - bb[1])
    return h, anchor


def paste_shadow(img, s, xy, blur=6, alpha=150, off=(4, 6)):
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0))
    a = s.split()[3].point(lambda v: int(v * alpha / 255))
    dark = Image.new('RGBA', s.size, (0, 0, 0, 255)); dark.putalpha(a)
    sh.alpha_composite(dark, (int(xy[0] + off[0]), int(xy[1] + off[1])))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    img.alpha_composite(s, (int(xy[0]), int(xy[1])))


# ---------------- neve ----------------
# zonas com texto/dados: a neve fica fora (com folga)
PRICE_ZONE = (60, 200, 800, 350)
PILL_ZONE = (66, 366, 430, 434)
HEADER_ZONE = (60, 40, 400, 110)
TOPRIGHT_ZONE = (940, 55, 1140, 95)
FOOTER_ZONE = (60, 600, 1140, 660)
SNOW_AVOID = [PRICE_ZONE, PILL_ZONE, HEADER_ZONE, TOPRIGHT_ZONE, FOOTER_ZONE]


def snow_flakes(seed=1, n=100, maxr=3.2):
    """Mesma sequência aleatória da arte aprovada; zonas fixas."""
    rnd = random.Random(seed)
    flakes = []
    tries = 0
    while len(flakes) < n and tries < n * 40:
        tries += 1
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in SNOW_AVOID):
            continue
        r = rnd.uniform(1.0, maxr)
        a = int(rnd.uniform(70, 200) * (0.55 + 0.45 * r / maxr))
        col = WHITE if rnd.random() < 0.7 else LAV
        flakes.append((x, y, r, a, col))
    return flakes


def snow(img, label_boxes=(), pad=0):
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x, y, r, a, col in snow_flakes():
        # tira só os flocos que tocariam as etiquetas H/L deste gráfico (os outros ficam iguais)
        if any(b[0] - pad - r <= x <= b[2] + pad + r and b[1] - pad - r <= y <= b[3] + pad + r for b in label_boxes):
            continue
        d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(col, a))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2.2)))
    img.alpha_composite(layer)


# ---------------- aplicação ----------------
MK_CX = 72 + 23          # centro do logomark do cabeçalho
HAT_W, HAT_ANGLE, HAT_AX, HAT_AY = 70, -24, MK_CX - 3, 74


def apply_christmas(img, label_boxes=()):
    """img: RGBA 1200x675 já renderizado com o card normal. Devolve RGBA com neve + gorro."""
    img = img.convert('RGBA')
    snow(img, label_boxes)
    h, anchor = hat_sprite(HAT_W, HAT_ANGLE)
    paste_shadow(img, h, (HAT_AX - anchor[0], HAT_AY - anchor[1]), blur=6, alpha=150)
    return img
