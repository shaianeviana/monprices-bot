#!/usr/bin/env python3
"""Render the @monprices price card (1200x675) with the LIVE MON price, a real 24h chart and a UTC timestamp.

  python3 make_post.py                 # fetch price, write post_latest.png (+ post_latest.txt), print caption
  python3 make_post.py --only-if-moved # exit code 10 (nothing written) unless price moved >= --step since last committed post
  python3 make_post.py --commit        # after you actually post, remember this price (drives the arrow + step logic)
  python3 make_post.py --price 0.0075  # offline LAYOUT test only (no chart/real data - never post it)
  python3 make_post.py --auto          # auto-post rule: render only when price is in a NEW round --level-step level
                                       #   (default 0.0001, level = floor(price / step)) AND the last committed post is
                                       #   at least --min-gap-min minutes ago (default 120 = 2 hours). No state yet -> render (first post).
                                       #   exit 10 = same level as last committed post; exit 11 = too soon; nothing written.
  python3 make_post.py --commit        # after a successful post: save price, level and post time to last_posted.json
  python3 make_post.py --commit-meta   # save state from post_latest.meta.json (the exact price that was rendered/posted); no fetch
  --state PATH                         # use another state file (testing)

Price source: Pyth Network, feed Crypto.MON/USD (MONAD / US DOLLAR), id 31491744...6cd1.
  Hermes /v2/updates/price/latest is used when PYTH_API_KEY is set (Hermes has required a key since Aug 2026);
  otherwise the same feed is read from the Pyth Core contract on Monad mainnet (public eth_call, no key).
24h change + chart: Pyth Benchmarks if available, otherwise CoinGecko (footer then says "pyth · chart coingecko").
If the Pyth price cannot be fetched or is stale the script exits non-zero; nothing is invented.
"""
import argparse, datetime, json, math, os, sys, time, urllib.request
from decimal import Decimal
from brand import *
import brand
import natal
import anonovo

COIN_ID = "monad"
API = "https://api.coingecko.com/api/v3/simple/price?ids=%s&vs_currencies=usd&include_24hr_change=true&include_last_updated_at=true" % COIN_ID
STATE = os.path.join(HERE, "last_posted.json")
OUT_PNG = os.path.join(HERE, "post_latest.png")
OUT_TXT = os.path.join(HERE, "post_latest.txt")
OUT_META = os.path.join(HERE, "post_latest.meta.json")
HANDLE = "@monprices"


def fetch_price():
    """Live MON/USD from Pyth. Exits non-zero if Pyth is unavailable or stale - never falls back to an invented price."""
    try:
        return fetch_pyth_price()
    except Exception as e:
        sys.exit("could not fetch the live MON price from Pyth: %s" % e)


def fetch_cg_24h_change():
    """24h change from CoinGecko (used only when Pyth history is unavailable)."""
    try:
        d = brand._get_json("https://api.coingecko.com/api/v3/simple/price?ids=monad&vs_currencies=usd&include_24hr_change=true")
        return d["monad"].get("usd_24h_change")
    except Exception:
        return None


def fmt_price(p, sig=4):
    """>=1 -> 12.34 (commas) ; <1 -> 4 significant digits, e.g. 0.007455 (no currency symbol)."""
    if p >= 1:
        return format(p, ",.2f")
    dec = max(2, sig - 1 - math.floor(math.log10(p)))
    return format(p, "." + str(dec) + "f")


def level_of(price, step):
    return int((Decimal(repr(price)) / Decimal(repr(step))).to_integral_value(rounding="ROUND_FLOOR"))


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return None


def render(price, chg, ts, chart, up, src_label="pyth"):
    W, H = 1200, 675
    img = backdrop(W, H)
    render.label_boxes = []
    d = ImageDraw.Draw(img)
    M = 72  # outer margin

    # --- header: logomark + custom wordmark / market label
    mk = logomark(46)
    glow_paste(img, mk, (M, 52), radius=14, alpha=0.5)
    wordmark(img, M + mk.width + 18, 52 + 23, 38)
    d = ImageDraw.Draw(img)
    d.text((W - M, 52 + 23), "MON/USD · LIVE", font=mono(20, 500), fill=rgba(LAV, 150), anchor="rm")
    d.line([(M, 128), (W - M, 128)], fill=rgba(LAV, 28), width=1)

    # --- price block, left aligned
    d.text((M, 166), "MONAD · MON", font=mono(22, 500), fill=rgba(PURPLE if False else LAV, 170), anchor="lm")
    ptxt = fmt_price(price)
    f_big = grotesk(176, 500)
    sym_f = grotesk(78, 400)
    d.text((M, 300), "$", font=sym_f, fill=rgba(PURPLE_LIGHT), anchor="ls")
    x_price = M + d.textlength("$", font=sym_f) + 10
    d.text((x_price, 300 + 40), ptxt, font=f_big, fill=rgba(WHITE), anchor="ls")

    # --- 24h delta chip
    col = CYAN if up else PINK
    if chg is not None:
        label = "%s%.2f%%" % ("+" if chg >= 0 else "−", abs(chg))
        ccol = CYAN if chg >= 0 else PINK
        f = mono(30, 600)
        tw = d.textlength(label, font=f) + 26
        cx0, cy0 = M, 372
        chip = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(chip).rounded_rectangle([cx0, cy0, cx0 + tw + 44, cy0 + 56], radius=10, fill=rgba(ccol, 34), outline=rgba(ccol, 120), width=2)
        img.alpha_composite(chip)
        d = ImageDraw.Draw(img)
        tx, ty = cx0 + 26, cy0 + 28
        tri = [(tx, ty + 8), (tx + 16, ty + 8), (tx + 8, ty - 8)] if chg >= 0 else [(tx, ty - 8), (tx + 16, ty - 8), (tx + 8, ty + 8)]
        d.polygon(tri, fill=rgba(ccol))
        d.text((tx + 28, ty), label, font=f, fill=rgba(ccol), anchor="lm")
        d.text((cx0 + tw + 44 + 18, cy0 + 28), "24H", font=mono(22, 500), fill=rgba(LAV, 150), anchor="lm")

    # --- chart (real 24h series) across the lower part
    cbox = (0, 400, W - 110, 585)
    if chart:
        end, hi, lo, pmin, pmax = line_chart(img, chart, cbox, line_color=(CYAN if up else PINK), width=4, y_pad=0.14, fade_left=0.28)
        d = ImageDraw.Draw(img)
        dot(img, end, 9, CYAN if up else PINK)
        d = ImageDraw.Draw(img)
        # high / low tags (mono, small): fully inside the side margins, clear of the 24h pill / "24H" row,
        # the footer divider and the drawn chart line
        tag_font = mono(18, 500)
        pill_bottom = 372 + 56
        safe_top = pill_bottom + 10          # labels may not go above this in the pill / 24H band
        footer_y = H - 78
        drawn = getattr(line_chart, "last_path", None) or [hi, lo]

        def line_ys(xa, xb):
            ys = [y for x, y in drawn if xa <= x <= xb]
            for (x1, y1), (x2, y2) in zip(drawn, drawn[1:]):
                if x2 > x1:
                    for xx in (xa, xb):
                        if x1 <= xx <= x2:
                            ys.append(y1 + (y2 - y1) * (xx - x1) / (x2 - x1))
            return (min(ys), max(ys)) if ys else (None, None)

        def tag_x(cx, text):
            half = d.textlength(text, font=tag_font) / 2 + 1
            return min(max(cx, M + half), W - M - half)

        def box(cx, cy, text):
            return d.textbbox((cx, cy), text, font=tag_font, anchor="mm")

        def hits_dot(b):
            return b[0] - 10 <= end[0] <= b[2] + 10 and b[1] - 10 <= end[1] <= b[3] + 10

        # --- high tag
        hi_txt = "H " + fmt_price(pmax)
        hx = tag_x(hi[0], hi_txt)
        hy = hi[1] - 22
        b = box(hx, hy, hi_txt)
        top_line = line_ys(b[0] - 3, b[2] + 3)[0]
        ok_above = b[1] >= safe_top and (top_line is None or b[3] + 5 <= top_line) and not hits_dot(b)
        if not ok_above:
            # sit in the band just under the pill row, beside the peak, where the line has fallen away
            hy = safe_top - box(hx, 0, hi_txt)[1]
            half = d.textlength(hi_txt, font=tag_font) / 2 + 1
            placed = False
            for dist in range(0, W, 4):
                for sgn in ((1, -1) if dist else (0,)):
                    cx = hi[0] + sgn * dist
                    if cx - half < M or cx + half > W - M:
                        continue
                    b = box(cx, hy, hi_txt)
                    tl = line_ys(b[0] - 3, b[2] + 3)[0]
                    if (tl is None or b[3] + 6 <= tl) and not hits_dot(b):
                        hx, placed = cx, True
                        break
                if placed:
                    break
            if not placed:
                # flat top: put the tag just under the line around the peak
                hx = tag_x(hi[0], hi_txt)
                b = box(hx, 0, hi_txt)
                hy = line_ys(b[0] - 3, b[2] + 3)[1] + 8 - b[1]
        d.text((hx, hy), hi_txt, font=tag_font, fill=rgba(LAV, 170), anchor="mm")
        render.label_boxes.append(box(hx, hy, hi_txt))

        # --- low tag
        lo_txt = "L " + fmt_price(pmin)
        lx = tag_x(lo[0], lo_txt)
        ly = lo[1] + 24
        b = box(lx, ly, lo_txt)
        under = line_ys(b[0] - 3, b[2] + 3)[1]
        if under is not None and b[1] < under + 6:
            ly += under + 6 - b[1]
            b = box(lx, ly, lo_txt)
        if b[3] > footer_y - 8:
            ly -= b[3] - (footer_y - 8)
        d.text((lx, ly), lo_txt, font=tag_font, fill=rgba(LAV, 170), anchor="mm")
        render.label_boxes.append(box(lx, ly, lo_txt))

    # --- footer: handle · UTC stamp · source
    d.line([(M, H - 78), (W - M, H - 78)], fill=rgba(LAV, 28), width=1)
    d.text((M, H - 44), HANDLE, font=grotesk(28, 600), fill=rgba(WHITE), anchor="lm")
    when = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) if ts else datetime.datetime.now(datetime.timezone.utc)
    d.text((W - M, H - 44), when.strftime("%Y-%m-%d %H:%M UTC") + " · " + src_label, font=mono(20, 400), fill=rgba(LAV, 150), anchor="rm")
    render.label_boxes_done = list(render.label_boxes)
    if natal.christmas_active():
        # mesmo ponto de partida da arte aprovada: card normal em RGB convertido para RGBA (alfa 255)
        img = natal.apply_christmas(img.convert("RGB").convert("RGBA"), render.label_boxes_done)
    elif anonovo.new_year_active():
        price_box = d.textbbox((x_price, 340), ptxt, font=f_big, anchor="ls")
        sym_box = d.textbbox((M, 300), "$", font=sym_f, anchor="ls")
        price_box = (min(sym_box[0], price_box[0]), min(sym_box[1], price_box[1]), price_box[2], max(sym_box[3], price_box[3]))
        path = (getattr(line_chart, "last_path", None) or []) if chart else []
        img = anonovo.apply_new_year(img.convert("RGB").convert("RGBA"), price_box, render.label_boxes_done, path)
    return img.convert("RGB")


PURPLE_LIGHT = (160, 142, 255)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--price", type=float, help="OFFLINE LAYOUT TEST ONLY: skip the API and use this price")
    ap.add_argument("--step", type=float, default=0.0005, help="min USD move vs last committed post for --only-if-moved (default 0.0005)")
    ap.add_argument("--only-if-moved", action="store_true")
    ap.add_argument("--commit", action="store_true", help="store this price as 'last posted'")
    ap.add_argument("--out", default=OUT_PNG)
    ap.add_argument("--auto", action="store_true", help="apply the auto-post rule (new level + min gap)")
    ap.add_argument("--level-step", type=float, default=0.0001)
    ap.add_argument("--min-gap-min", type=float, default=120)
    ap.add_argument("--state", default=None, help="state file (default last_posted.json)")
    ap.add_argument("--commit-meta", action="store_true", help="save state from post_latest.meta.json (no fetch, no render)")
    a = ap.parse_args()
    global STATE
    if a.state:
        STATE = os.path.abspath(a.state)

    if a.commit_meta:
        try:
            meta = json.load(open(OUT_META))
        except Exception as e:
            sys.exit("no post_latest.meta.json to commit: %s" % e)
        json.dump({"price": meta["price"], "level": meta["level"], "level_step": meta["level_step"],
                   "posted_at": int(time.time()), "time": meta.get("price_time") or meta["created_at"]}, open(STATE, "w"))
        print("state saved: level %s price %s" % (meta["level"], meta["price"]))
        return

    if a.price is not None:
        price, chg, ts, test = a.price, None, None, True
        via = None
    else:
        (price, ts, via), test = fetch_price(), False
        chg = None

    st = load_state()
    level = level_of(price, a.level_step)
    if a.auto and not test:
        if st:
            last_level = st.get("level")
            if last_level is None or st.get("level_step", a.level_step) != a.level_step:
                last_level = level_of(st["price"], a.level_step)
            if level == last_level:
                print("SKIP: level %d == last committed level %d" % (level, last_level), file=sys.stderr)
                sys.exit(10)
            last_t = st.get("posted_at", st.get("time"))
            gap = (time.time() - last_t) / 60.0 if last_t else 1e9
            if gap < a.min_gap_min:
                print("SKIP: last committed post %.1f min ago < %.1f min" % (gap, a.min_gap_min), file=sys.stderr)
                sys.exit(11)
    if st and a.only_if_moved and abs(price - st["price"]) < a.step:
        print("SKIP: moved %.6f < step %.6f" % (abs(price - st["price"]), a.step), file=sys.stderr)
        sys.exit(10)
    if st:
        last_level = st.get("level")
        if last_level is None or st.get("level_step", a.level_step) != a.level_step:
            last_level = level_of(st["price"], a.level_step)
        up = level >= last_level          # arrow compares level vs last committed level
    else:
        up = None                        # first post: decided from the 24h change below
    chart = None if test else fetch_chart(1, "24h")
    chart_src = CHART_SOURCE if chart else None
    if not test:
        if chart_src == "pyth" and chart and chart[0][1]:
            chg = (price / chart[0][1] - 1) * 100          # 24h change from Pyth history
        else:
            chg = fetch_cg_24h_change()                    # fallback: CoinGecko 24h change
    if up is None:
        up = (chg or 0) >= 0
    src_label = "pyth" if chart_src in (None, "pyth") else "pyth · chart coingecko"
    if test:
        src_label = "TEST"
    render(price, chg, ts, chart, up, src_label).save(a.out)

    arrow = "▲" if up else "▼"
    caption = "%s MON %s" % (arrow, fmt_price(price))
    if chg is not None:
        caption += " · %s%.2f%% 24h" % ("+" if chg >= 0 else "−", abs(chg))
    open(OUT_TXT, "w").write(caption + "\n")
    if not test:
        import hashlib
        json.dump({"price": price, "level": level, "level_step": a.level_step, "caption": caption,
                   "created_at": int(time.time()), "price_time": ts,
                   "image_sha256": hashlib.sha256(open(a.out, "rb").read()).hexdigest()}, open(OUT_META, "w"))
    if test:
        print("[TEST PRICE - NOT LIVE - do not post]", file=sys.stderr)
    if a.commit and not test:
        json.dump({"price": price, "level": level, "level_step": a.level_step,
                   "posted_at": int(time.time()), "time": ts or int(time.time())}, open(STATE, "w"))
    print(caption)
    print("image:", a.out, "| price: Pyth %s (%s) | chart: %s | points: %s" %
          (via, PYTH_FEED_ID, chart_src, len(chart) if chart else 0), file=sys.stderr)


if __name__ == "__main__":
    main()
