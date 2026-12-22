#!/usr/bin/env python3
"""画主页用的动画 SVG：主视觉、12 张 skill 卡片、图鉴横幅。每张都有昼夜两版（*-light.svg / *-dark.svg）。

用法：
    uv run --with fonttools --with brotli --with pillow python scripts/art.py

字体放在 .fonts/（不进仓库）：Fraunces、JetBrains Mono 取自 syydaniel.github.io 的 public/fonts，
NotoSerifSC.ttf 取自 google/fonts。GitHub 上的 SVG 读不到网页字体，所以文字全部转成了轮廓。

动画只用 CSS，系统设置了「减少动态效果」时自动停在一张完整的静帧上。
"""
import base64
import io
import json
import math
import random
from functools import lru_cache
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
FONTS, OUT = ROOT / ".fonts", ROOT / "assets"
STARS = json.loads((ROOT / "data" / "stars.json").read_text("utf-8")) if (ROOT / "data" / "stars.json").exists() else {}

# 配色照 syydaniel.github.io 的 theme.css：宣纸、墨、黛青、朱砂、赭石，夜里一套、白天一套
INK = {
    "light": dict(paper="#f3efe6", card="#efebe2", raised="#faf7f0", ink="#15191a", ink2="#262c2b", ink3="#4d5753", ink4="#5d6865", faint="#a7afaa", wash="#cfd2ca",
                  dai="#2f5e5a", dai2="#3f7570", shi="#3b5f86", zhu="#bd3620", ochre="#8a6d3a", moss="#52705f", edge="#d9d4c8", seal="#bd3620", onseal="#f7ecdc"),
    "dark": dict(paper="#121516", card="#171b1c", raised="#1f2526", ink="#ece7dc", ink2="#cfcac0", ink3="#a9a69c", ink4="#8f8f86", faint="#5f6360", wash="#3c4341",
                 dai="#7fb6ae", dai2="#9ccbc3", shi="#86a7c9", zhu="#d9583a", ochre="#c9a46a", moss="#8fae9c", edge="#2a3031", seal="#bd3620", onseal="#f7ecdc"),
}
FACES = {
    "serif": ("fraunces-normal-100-900-latin.woff2", dict(opsz=144, wght=330, SOFT=0, WONK=0)),
    "italic": ("fraunces-italic-100-900-latin.woff2", dict(opsz=144, wght=330, SOFT=0, WONK=1)),
    "text": ("fraunces-normal-100-900-latin.woff2", dict(opsz=18, wght=400, SOFT=0, WONK=0)),
    "mono": ("jetbrains-mono-normal-400-500-latin.woff2", dict(wght=450)),
    "song": ("NotoSerifSC.ttf", dict(wght=500)),
    "songb": ("NotoSerifSC.ttf", dict(wght=700)),
    "songx": ("NotoSerifSC.ttf", dict(wght=900)),
}


@lru_cache(None)
def face(name):
    file, axes = FACES[name]
    f = TTFont(FONTS / file)
    f = instantiateVariableFont(f, axes)
    return f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"]


def n(v, d=1):
    s = f"{v:.{d}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def text(s, x, y, size, fill, font="song", anchor="start", track=0, latin="text", extra=""):
    """把一行字转成轮廓。中文字体里混排的英文和数字用 latin 指定的字体。"""
    runs, w = [], 0
    for ch in s:
        f = font
        if font.startswith("song") and ord(ch) < 0x2000 and ch != " ":
            f = latin
        _, _, cmap, upm, hmtx = face(f)
        g = cmap.get(ord(ch))
        if g is None:
            f = "songb" if font == "songb" else "song"
            _, _, cmap, upm, hmtx = face(f)
            g = cmap[ord(ch)]
        runs.append((f, g, w))
        w += hmtx[g][0] * size / upm + track
    w -= track
    ox = x - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
    out = ""
    for f, g, dx in runs:
        _, gs, _, upm, _ = face(f)
        k = size / upm
        pen = SVGPathPen(gs, ntos=lambda v: n(v, 2 if size < 40 else 1))
        gs[g].draw(TransformPen(pen, Transform(k, 0, 0, -k, ox + dx, y)))
        out += pen.getCommands()
    return f'<path fill="{fill}" d="{out}"{" " + extra if extra else ""}/>'


def width_of(s, size, font="song", track=0, latin="text"):
    w = 0
    for ch in s:
        f = latin if font.startswith("song") and ord(ch) < 0x2000 and ch != " " else font
        _, _, cmap, upm, hmtx = face(f)
        if ord(ch) not in cmap:
            _, _, cmap, upm, hmtx = face("song")
        w += hmtx[cmap[ord(ch)]][0] * size / upm + track
    return w - track


def svg(w, h, body, css="", title="", r=12, bg=None, edge=None, defs=""):
    """外框：圆角底、描边、全部动画的「减少动态效果」开关。"""
    frame = f'<rect width="{w}" height="{h}" rx="{r}" fill="{bg}"/>' if bg else ""
    line = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r}" fill="none" stroke="{edge}"/>' if edge else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">'
            f'<title>{title}</title><style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<defs><clipPath id="frame"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>{defs}</defs>'
            f'<g clip-path="url(#frame)">{frame}{body}{line}</g></svg>\n')


def poly(pts, close=False):
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in pts) + ("Z" if close else "")


# ---------------------------------------------------------------- 主视觉

def hero(c, mode):
    W, H, BEAM = 1280, 500, 846
    d = json.loads((ROOT / "data" / "lat30.json").read_text("utf-8"))
    t0, t1 = d["t0"], 247.3
    PX, LOOP = 26, 124                       # 每秒音乐 26 px；整圈 124 秒走完，是原曲速度的两倍
    total = (t1 - t0) * PX
    SEA, UP = 372, 7.3                       # 海平面的 y；每个半音 7.3 px
    X = lambda t: (t - t0) * PX
    Y = lambda s: SEA - s * (UP if s > 0 else 4.6)
    START = 41                               # 一打开时光柱停在乐曲第 41 秒，青藏高原正在过来
    off = X(START)
    shift = lambda k: BEAM - off + k * total  # 地形组的 x 偏移

    terr = [(X(t), Y(s)) for t, s in d["terrain"]]
    terr = [(0, terr[0][1])] + terr + [(total, terr[-1][1])]

    def at(x):
        lo, hi = 0, len(terr) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            lo, hi = (m, hi) if terr[m][0] <= x else (lo, m)
        (x0, y0), (x1, y1) = terr[lo], terr[hi]
        return y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 > x0 else 0)

    # 地形下面的等高线：同一条线，越往下抹得越平
    grid = 14
    xs = [i * total / round(total / grid) for i in range(round(total / grid) + 1)]
    base = [at(x) for x in xs]
    m = len(base) - 1
    def blur(v, r):
        return [sum(v[(i + j) % m] for j in range(-r, r + 1)) / (2 * r + 1) for i in range(m)] + [0]
    contours = ""
    for k, (r, gap, op) in enumerate([(2, 13, .5), (4, 29, .38), (8, 48, .28), (14, 70, .2), (22, 94, .13)]):
        v = blur(base, r)
        v[-1] = v[0]
        pts = [(x, (y - SEA) * (1 - .16 * (k + 1)) + SEA + gap) for x, y in zip(xs, v)]
        contours += f'<path d="{poly(pts)}" stroke="{c["zhu"] if k == 2 else c["dai"]}" stroke-opacity="{op}" stroke-width="1.1"/>'
    # 远山：大尺度的轮廓，走得慢一半
    far_total = total / 2
    fv = blur(base, 9)
    fv[-1] = fv[0]
    far = [(x / 2, SEA - max(0, (SEA - y)) * 1.12 - 12) for x, y in zip(xs, fv)]
    far_d = poly(far) + f"L{n(far_total)} {SEA}L0 {SEA}Z"

    notes = "".join(f'M{n(X(t))} {n(Y(s) - 15)}h{n(max(3, dur * PX - 3))}' for t, dur, s in d["notes"])
    # 光柱上的小球：音一换就跳到新的高度
    keys, prev = [], None
    span = t1 - t0
    pct = lambda t: ((t - START) % span) / span * 100
    seq = sorted((pct(t), Y(s) - 15) for t, _, s in d["notes"])
    cur = [Y(s) - 15 for t, dur, s in d["notes"] if t <= START][-1]
    frames = [f"0%{{transform:translateY({n(cur)}px)}}"]
    for p, y in seq:
        if abs(y - cur) > .5:
            frames.append(f"{n(max(0, p - .06), 2)}%{{transform:translateY({n(cur)}px)}}{n(min(100, p + .05), 2)}%{{transform:translateY({n(y)}px)}}")
            cur = y
    frames.append(f"to{{transform:translateY({n([Y(s) - 15 for t, dur, s in d['notes'] if t <= START][-1])}px)}}")

    # 走到哪里，用哪里的音阶和领奏乐器
    labels, lcss = "", ""
    for i, (zh, scale, lead, a, b) in enumerate(d["regions"]):
        pa, pb = pct(a), pct(b)
        on = a <= START < b
        if on:                               # 开场就亮着，跨过循环的接缝
            fr = f"0%,{n(pb - .3, 2)}%{{opacity:1}}{n(pb, 2)}%,{n(pa, 2)}%{{opacity:0}}{n(min(100, pa + .3), 2)}%,to{{opacity:1}}"
        else:
            fr = f"0%,{n(pa, 2)}%{{opacity:0}}{n(pa + .3, 2)}%,{n(pb - .3, 2)}%{{opacity:1}}{n(pb, 2)}%,to{{opacity:0}}"
        lcss += f"@keyframes r{i}{{{fr}}}.r{i}{{opacity:{int(on)};animation:r{i} {LOOP}s linear infinite}}"
        labels += (f'<g class="r{i}">{text(zh, BEAM + 18, 92, 27, c["ink"], "songb")}'
                   f'{text(scale + (" · " + lead if lead else ""), BEAM + 18, 119, 14.5, c["ink3"], "song")}</g>')

    # 右上角：从北极往下看的地球，光点沿着北纬 30° 走一圈
    gx, gy, gr = 1190, 92, 48
    lat = gr * math.cos(math.radians(30))
    circ = 2 * math.pi * lat
    merid = "".join(f'M{gx} {gy}L{n(gx + gr * math.cos(a))} {n(gy + gr * math.sin(a))}' for a in [i * math.pi / 6 for i in range(12)])
    globe = (f'<g fill="none"><circle cx="{gx}" cy="{gy}" r="{gr}" stroke="{c["ink4"]}" stroke-opacity=".7"/>'
             f'<circle cx="{gx}" cy="{gy}" r="{n(gr * .5)}" stroke="{c["faint"]}" stroke-opacity=".5"/><path d="{merid}" stroke="{c["faint"]}" stroke-opacity=".38"/>'
             f'<circle cx="{gx}" cy="{gy}" r="{n(lat)}" stroke="{c["ochre"]}" stroke-width="1.6" stroke-opacity=".55"/>'
             f'<circle class="arc" cx="{gx}" cy="{gy}" r="{n(lat)}" stroke="{c["zhu"]}" stroke-width="2.4" stroke-dasharray="{n(circ)}" stroke-dashoffset="{n(circ * (1 - .02))}" transform="rotate(-90 {gx} {gy})"/></g>'
             f'<g class="orb"><circle cx="{gx}" cy="{n(gy - lat)}" r="4.6" fill="{c["zhu"]}"/></g>')

    css = (f"@keyframes go{{from{{transform:translateX({n(shift(0))}px)}}to{{transform:translateX({n(shift(-1))}px)}}}}.go{{transform:translateX({n(shift(0))}px);animation:go {LOOP}s linear infinite}}"
           f"@keyframes far{{from{{transform:translateX({n(BEAM - off / 2)}px)}}to{{transform:translateX({n(BEAM - off / 2 - far_total)}px)}}}}.far{{transform:translateX({n(BEAM - off / 2)}px);animation:far {LOOP}s linear infinite}}"
           f"@keyframes ball{{{''.join(frames)}}}.ball{{transform:translateY({n([Y(s) - 15 for t, dur, s in d['notes'] if t <= START][-1])}px);animation:ball {LOOP}s linear infinite}}"
           f"@keyframes orb{{to{{transform:rotate(-360deg)}}}}.orb{{transform-origin:{gx}px {gy}px;animation:orb {LOOP}s linear infinite}}"
           f"@keyframes arc{{from{{stroke-dashoffset:{n(circ)}}}to{{stroke-dashoffset:{n(2 * circ)}}}}}.arc{{animation:arc {LOOP}s linear infinite}}"
           "@keyframes pulse{0%,to{transform:scale(1);opacity:.45}50%{transform:scale(1.5);opacity:.12}}.pulse{animation:pulse 1.25s ease-in-out infinite}" + lcss)
    defs = (f'<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c["ochre"]}" stop-opacity="0"/><stop offset=".3" stop-color="{c["ochre"]}" stop-opacity=".55"/><stop offset="1" stop-color="{c["ochre"]}" stop-opacity=".9"/></linearGradient>'
            f'<linearGradient id="glow" x1="0" x2="1"><stop offset="0" stop-color="{c["ochre"]}" stop-opacity="0"/><stop offset=".5" stop-color="{c["ochre"]}" stop-opacity="{.2 if mode == "dark" else .17}"/><stop offset="1" stop-color="{c["ochre"]}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="land" x1="0" y1="{SEA - 210}" x2="0" y2="{SEA + 20}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{c["dai"]}" stop-opacity=".3"/><stop offset="1" stop-color="{c["dai"]}" stop-opacity=".04"/></linearGradient>'
            f'<linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{c["paper"]}"/><stop offset=".62" stop-color="{c["paper"]}" stop-opacity=".82"/><stop offset="1" stop-color="{c["paper"]}" stop-opacity="0"/></linearGradient>'
            f'<clipPath id="now"><rect x="{BEAM - 15}" y="0" width="30" height="{H}"/></clipPath><clipPath id="past"><rect x="0" y="0" width="{BEAM - 15}" height="{H}"/></clipPath>'
            f'<path id="t" d="{poly(terr)}"/><path id="n" d="{notes}"/>')
    twice = lambda ref, tot=total: f'<use href="#{ref}"/><use href="#{ref}" x="{n(tot)}"/><use href="#{ref}" x="{n(-tot)}"/>'
    land = f'<path fill="url(#land)" d="{poly(terr)}L{n(total)} {SEA + 140}L0 {SEA + 140}Z" id="l"/>'
    farp = f'<path fill="{c["dai"]}" fill-opacity=".1" d="{far_d}" id="f"/>'
    body = (
        f'<g class="far">{farp}<use href="#f" x="{n(far_total)}"/><use href="#f" x="{n(-far_total)}"/></g>'
        f'<line x1="0" x2="{W}" y1="{SEA}" y2="{SEA}" stroke="{c["ink4"]}" stroke-opacity=".32" stroke-dasharray="2 6"/>'
        f'<g class="go">{land}<use href="#l" x="{n(total)}"/><use href="#l" x="{n(-total)}"/>'
        f'<g id="c" fill="none">{contours}</g><use href="#c" x="{n(total)}"/><use href="#c" x="{n(-total)}"/>'
        f'<g fill="none" stroke="{c["dai"]}" stroke-width="1.7" stroke-linejoin="round">{twice("t")}</g>'
        f'<g fill="none" stroke="{c["ink3"]}" stroke-opacity=".6" stroke-width="3" stroke-linecap="round">{twice("n")}</g></g>'
        f'<rect x="{BEAM - 70}" width="140" height="{H}" fill="url(#glow)"/><line x1="{BEAM}" x2="{BEAM}" y1="0" y2="{H}" stroke="url(#beam)" stroke-width="1.6"/>'
        f'<g clip-path="url(#past)"><g class="go" fill="none" stroke="{c["ochre"]}" stroke-width="3" stroke-linecap="round">{twice("n")}</g></g>'
        f'<g clip-path="url(#now)"><g class="go" fill="none" stroke="{c["zhu"]}" stroke-width="5" stroke-linecap="round">{twice("n")}</g></g>'
        f'<g class="ball"><circle class="pulse" cx="{BEAM}" r="13" style="transform-origin:{BEAM}px 0" fill="{c["zhu"]}" opacity=".35"/><circle cx="{BEAM}" r="5.4" fill="{c["zhu"]}"/></g>'
        f'<rect width="620" height="{H}" fill="url(#fade)"/>'
        + text("沈", 58, 106, 38, c["ink"], "song") + text("亦", 58, 158, 38, c["ink"], "song") + text("旸", 58, 210, 38, c["ink"], "song")
        + seal(56, 234, 42, c)
        + text("Yiyang", 130, 164, 138, c["ink"], "serif", track=-5) + text("Shen", 130, 297, 138, c["dai"], "italic", track=-4)
        + text("环境建模，摄影，用代码做视频", 134, 352, 21, c["ink2"], "song", track=1.2)
        + labels + globe
        + text("沿北纬 30° 向西绕地球一圈的真实海拔，写成 370 个音", 1244, 472, 13, c["ink4"], "song", "end", track=.4))
    return svg(W, H, body, css, "Yiyang Shen 沈亦旸：北纬 30° 的真实地形从一根固定的光前流过，经过的音会亮起来", 14, c["paper"], c["edge"], defs)


def seal(x, y, s, c):
    k = s / 100
    g = "".join(text(ch, cx, cy, 34, c["onseal"], "songx", "middle") for ch, cx, cy in [("沈", 71, 43), ("旸", 29, 43), ("亦", 71, 84), ("印", 29, 84)])
    return f'<g transform="translate({x} {y}) scale({n(k, 3)})"><path fill="{c["seal"]}" d="M7 10C24 6 52 5 93 8C95 32 96 62 92 93C62 96 30 95 9 91C5 62 4 34 7 10Z"/>{g}</g>'


# ---------------------------------------------------------------- skill 卡片：上面一小段动画讲它做的事，下面名字和一句话

CW, CH, MH = 264, 210, 124


def card(repo, name, line, motif, c):
    css, art, defs = motif(c)
    star = STARS.get(repo)
    body = (f'<rect width="{CW}" height="{MH}" fill="{c["raised"]}"/><g>{art}</g><line x1="0" x2="{CW}" y1="{MH}" y2="{MH}" stroke="{c["edge"]}"/>'
            + text(name, 16, 156, 21, c["ink"], "songb")
            + text(line, 16, 180, 12.6, c["ink3"], "song")
            + text(repo, 16, 199, 9.6, c["ink4"], "mono")
            + f'<text class="star" x="{CW - 16}" y="156" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{c["ochre"]}">{"★ " + str(star) if star else ""}</text>')
    return svg(CW, CH, body, css, f"{name} {repo}：{line}", 10, c["card"], c["edge"], defs)


def bars(rows, x, y, gap, h, fill):
    return "".join(f'<rect x="{n(x + a)}" y="{n(y + i * gap)}" width="{n(w)}" height="{h}" rx="{h / 2}" fill="{fill}"/>' for i, row in enumerate(rows) for a, w in row)


def m_renwei(c):
    """稿子里整齐划一的一行被朱笔划掉，换上手写的一行。"""
    rows = [[(0, 46), (52, 60), (118, 34)], [(0, 70), (76, 40), (122, 54)], [(0, 38), (44, 38), (88, 38), (132, 38)], [(0, 58), (64, 80)]]
    x, y = 42, 27
    hand = "M42 63c7-9 11 7 17-1s9-7 13 1 10 4 15-3 9 8 16 1 12-6 17 1 9-7 15-2 12 5 17-2 10 6 17 1 9-4 14 0"
    css = ("@keyframes a{0%,18%{stroke-dashoffset:190}32%,92%{stroke-dashoffset:0}to{stroke-dashoffset:0;opacity:0}}@keyframes b{0%,36%{stroke-dashoffset:230}62%,92%{stroke-dashoffset:0}to{stroke-dashoffset:0;opacity:0}}"
           "@keyframes d{0%,30%{opacity:1}40%,92%{opacity:.28}to{opacity:1}}.a{stroke-dasharray:190;animation:a 6s ease-in-out infinite}.b{stroke-dasharray:230;animation:b 6s ease-in-out infinite}.d{opacity:.28;animation:d 6s infinite}")
    y3 = y + 2 * 24
    art = (bars(rows[:2], x, y - 6, 18, 6, c["faint"]) + f'<g class="d">{bars([rows[2]], x, y3 + 5, 0, 6, c["faint"])}</g>' + bars([rows[3]], x, y3 + 24, 0, 6, c["faint"])
           + f'<path class="a" d="M36 {y3 + 10}C90 {y3 + 4} 150 {y3 + 13} 220 {y3 + 6}" fill="none" stroke="{c["zhu"]}" stroke-width="2.4" stroke-linecap="round"/>'
           + f'<path class="b" d="{hand}" fill="none" stroke="{c["zhu"]}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')
    return css, art, ""


def wave(seed, k=34, amp=1.0):
    r = random.Random(seed)
    env = [abs(math.sin(i * .42 + seed)) * .7 + .3 for i in range(k)]
    return [max(.12, e * (.45 + .55 * r.random()) * amp) for e in env]


def m_kaikou(c):
    """同一句念四遍，另一个 AI 回听，挑出最好的一遍。"""
    art = ""
    for i in range(4):
        y = 24 + i * 26
        bar = "".join(f"M{n(50 + j * 5.2)} {n(y - h * 9)}v{n(h * 18)}" for j, h in enumerate(wave(i * 3 + 2)))
        art += f'<path d="{bar}" stroke="{c["faint"]}" stroke-width="2.4" stroke-linecap="round"/>' + text(str(i + 1), 32, y + 4, 11, c["ink4"], "mono", "middle")
        if i == 2:
            art += f'<path class="hit" d="{bar}" stroke="{c["zhu"]}" stroke-width="2.4" stroke-linecap="round"/>'
    css = ("@keyframes s{0%,14%{transform:translateY(0)}20%,34%{transform:translateY(26px)}40%,54%{transform:translateY(78px)}60%,96%{transform:translateY(52px)}to{transform:translateY(0)}}"
           "@keyframes h{0%,60%{opacity:0}66%,95%{opacity:1}to{opacity:0}}.s{transform:translateY(52px);animation:s 7s cubic-bezier(.5,0,.2,1) infinite}.hit{animation:h 7s infinite}")
    art += f'<rect class="s" x="20" y="11" width="216" height="26" rx="6" fill="none" stroke="{c["zhu"]}" stroke-width="1.5"/>'
    return css, art, ""


def m_shaguo(c):
    """一支麦克风，十二条打乱编号的盲选，最后挑中一条。"""
    art = (f'<g fill="none" stroke="{c["dai"]}"><circle class="p" cx="74" cy="52" r="30"/><circle class="p q" cx="74" cy="52" r="30"/></g>'
           f'<rect x="62" y="24" width="24" height="44" rx="12" fill="{c["dai"]}"/><path d="M66 36h16M66 43h16M66 50h16" stroke="{c["raised"]}" stroke-opacity=".5" stroke-width="1.6"/>'
           f'<path d="M54 54a20 20 0 0 0 40 0M74 74v18M60 94h28" fill="none" stroke="{c["ink2"]}" stroke-width="3" stroke-linecap="round"/>')
    order = [7, 2, 11, 5, 9, 1, 12, 4, 8, 3, 10, 6]
    for i, k in enumerate(order):
        x, y = 140 + i % 4 * 28, 34 + i // 4 * 28
        art += f'<circle cx="{x}" cy="{y}" r="10.5" fill="{c["card"]}" stroke="{c["faint"]}"/>' + text(str(k), x, y + 3.6, 10, c["ink3"], "mono", "middle")
    x, y = 140 + 2 * 28, 34 + 28
    art += f'<g class="w"><circle cx="{x}" cy="{y}" r="12.5" fill="{c["zhu"]}"/>{text("12", x, y + 3.8, 10.5, c["onseal"], "mono", "middle")}</g>'
    hop = [(0, -28), (28, 0), (-56, 28), (-28, -28), (0, 0)]
    fr = "".join(f"{i * 11}%,{i * 11 + 8}%{{transform:translate({a}px,{b}px)}}" for i, (a, b) in enumerate(hop))
    css = (f"@keyframes o{{{fr}52%,to{{transform:translate(0,0)}}}}@keyframes z{{0%,44%{{opacity:0}}48%,95%{{opacity:1}}to{{opacity:0}}}}.o{{animation:o 6s cubic-bezier(.5,0,.2,1) infinite}}.w{{animation:z 6s infinite}}"
           "@keyframes p{0%{transform:scale(.5);opacity:.7}to{transform:scale(1.35);opacity:0}}.p{transform-origin:74px 52px;animation:p 2.4s ease-out infinite}.q{animation-delay:-1.2s}")
    art += f'<circle class="o" cx="{x}" cy="{y}" r="13.5" fill="none" stroke="{c["zhu"]}" stroke-width="1.8"/>'
    return css, art, ""


def m_kazi(c):
    """播放头扫过一句话，念到关键词，画面正好落下来。"""
    words, x0, step = "画面落在这个字上", 30, 26
    css, art = "", f'<line x1="22" x2="242" y1="104" y2="104" stroke="{c["faint"]}"/>'
    D = 4.8
    for i, ch in enumerate(words):
        x = x0 + i * step + 11
        key = ch == "字"
        art += (f'<g class="{"k" if key else ""}">' if key else "") + f'<rect x="{x - 11}" y="72" width="22" height="24" rx="4" fill="{c["zhu"] if key else c["card"]}" stroke="{c["zhu"] if key else c["edge"]}"/>' + text(ch, x, 89.5, 15, c["onseal"] if key else c["ink2"], "songb", "middle") + ("</g>" if key else "")
        art += f'<path d="M{x - 11} 100v8" stroke="{c["faint"]}"/>'
    kx = x0 + 6 * step + 11
    hit = (kx - 22) / 220 * 88
    css = (f"@keyframes h{{0%{{transform:translateX(22px)}}88%,to{{transform:translateX(242px)}}}}.h{{transform:translateX({kx}px);animation:h {D}s linear infinite}}"
           f"@keyframes k{{0%,{n(hit - 1)}%{{transform:none}}{n(hit + 2)}%{{transform:translateY(-5px)}}{n(hit + 8)}%,to{{transform:none}}}}.k{{animation:k {D}s infinite}}"
           f"@keyframes f{{0%,{n(hit - 5)}%{{transform:translateY(-70px) scale(1);opacity:0}}{n(hit - 4)}%{{opacity:1}}{n(hit)}%{{transform:translateY(0) scale(1.12,.86)}}{n(hit + 4)}%{{transform:translateY(-5px) scale(.97,1.04)}}{n(hit + 7)}%,95%{{transform:none;opacity:1}}to{{opacity:0}}}}.f{{transform-origin:{kx}px 62px;animation:f {D}s infinite}}"
           f"@keyframes g{{0%,{n(hit)}%{{transform:scale(.4);opacity:0}}{n(hit + 1)}%{{opacity:.8}}{n(hit + 14)}%,to{{transform:scale(1.7);opacity:0}}}}.g{{opacity:0;transform-origin:{kx}px 44px;animation:g {D}s ease-out infinite}}")
    art += f'<circle class="g" cx="{kx}" cy="44" r="24" fill="none" stroke="{c["ochre"]}" stroke-width="2"/><circle class="f" cx="{kx}" cy="44" r="17" fill="{c["dai"]}"/>'
    art += f'<g class="h"><path d="M0 26V108" stroke="{c["zhu"]}" stroke-width="1.6"/><path d="M-5 20h10l-5 8z" fill="{c["zhu"]}"/></g>'
    return css, art, ""


def m_zhenshi(c):
    """同一个球，七个开关一个一个打开：光、纹理、反射、影子……"""
    cx, cy, r, D = 88, 58, 34, 9
    defs = (f'<radialGradient id="g1" cx=".34" cy=".28" r=".85"><stop offset="0" stop-color="#fff" stop-opacity=".62"/><stop offset=".42" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#04090a" stop-opacity=".62"/></radialGradient>'
            f'<radialGradient id="g3" cx=".62" cy=".9" r=".5"><stop offset="0" stop-color="{c["ochre"]}" stop-opacity=".75"/><stop offset="1" stop-color="{c["ochre"]}" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="g4"><stop offset="0" stop-color="#04090a" stop-opacity=".55"/><stop offset="1" stop-color="#04090a" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="g5"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="ball"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>')
    rnd = random.Random(4)
    spots = "".join(f'<ellipse cx="{n(cx - r + rnd.random() * 2 * r)}" cy="{n(cy - r + rnd.random() * 2 * r)}" rx="{n(2 + rnd.random() * 6)}" ry="{n(1 + rnd.random() * 2.6)}"/>' for _ in range(26))
    layers = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#g1)"/>',
              f'<g clip-path="url(#ball)" fill="#0a2422" fill-opacity=".3">{spots}</g>',
              f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#g3)"/>',
              f'<ellipse cx="{cx + 14}" cy="{cy + r + 5}" rx="46" ry="8" fill="url(#g4)"/>',
              f'<ellipse cx="{cx - 12}" cy="{cy - 15}" rx="11" ry="7.5" fill="url(#g5)"/>',
              f'<g stroke="{c["dai"]}" stroke-opacity=".35" stroke-width="2" stroke-linecap="round"><path d="M{cx + r + 6} {cy - 14}h16M{cx + r + 9} {cy}h22M{cx + r + 6} {cy + 14}h14"/></g>',
              f'<rect x="20" y="10" width="136" height="104" rx="6" fill="{c["ochre"]}" fill-opacity=".1"/>']
    art, css = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c["dai2"]}"/>', "@keyframes off{to{opacity:0}}"
    names = ["光", "纹理", "反射", "软影", "景深", "动糊", "调色"]
    for i, l in enumerate(layers):
        on = 6 + i * 11
        css += f"@keyframes l{i}{{0%,{on}%{{opacity:0}}{on + 4}%,95%{{opacity:1}}to{{opacity:0}}}}.l{i}{{animation:l{i} {D}s infinite}}@keyframes t{i}{{0%,{on}%{{transform:translateX(-11px)}}{on + 3}%,95%{{transform:none}}to{{transform:translateX(-11px)}}}}.t{i}{{animation:t{i} {D}s infinite}}"
        y = 17 + i * 15
        art = (f'<g class="l{i}">{l}</g>' + art if i in (3, 6) else art + f'<g class="l{i}">{l}</g>')
        art += (f'<rect x="178" y="{y - 5}" width="23" height="11" rx="5.5" fill="{c["wash"]}"/><rect class="l{i}" x="178" y="{y - 5}" width="23" height="11" rx="5.5" fill="{c["dai"]}"/>'
                f'<circle class="t{i}" cx="195.5" cy="{y + .5}" r="4" fill="{c["raised"]}"/>' + text(names[i], 210, y + 4.4, 11, c["ink3"], "song"))
    return css, art, defs


def m_xiaoka(c):
    """小卡：电视机脑袋，会眨眼、会点头、会竖大拇指。"""
    shell, shade, dark = "#f1dfc4", "#d9c3a3", "#0d1416"
    css = ("@keyframes hd{0%,to{transform:rotate(-5deg)}30%{transform:rotate(4deg) translateY(1px)}55%{transform:rotate(3deg)}75%{transform:rotate(-6deg) translateY(-1px)}}.hd{transform:rotate(-5deg);transform-origin:132px 74px;animation:hd 4.6s ease-in-out infinite}"
           "@keyframes bl{0%,44%,50%,82%,88%,to{transform:scaleY(1)}47%,85%{transform:scaleY(.08)}}.bl{transform-origin:132px 46px;animation:bl 4.6s infinite}"
           "@keyframes lp{0%,to{opacity:.25}50%{opacity:.75}}.lp{animation:lp 1.6s ease-in-out infinite}@keyframes ar{0%,to{transform:rotate(6deg)}50%{transform:rotate(-14deg)}}.ar{transform-origin:154px 92px;animation:ar 2.3s ease-in-out infinite}"
           "@keyframes bd{0%,to{transform:none}50%{transform:translateY(1.6px)}}.bd{animation:bd 2.3s ease-in-out infinite}")
    art = (f'<ellipse cx="136" cy="121" rx="46" ry="5" fill="{c["ink"]}" opacity=".12"/><g transform="translate(14.500 13.600) scale(.89)"><g class="bd">'
           f'<path d="M111 90c-9 6-13 14-14 23" fill="none" stroke="{shade}" stroke-width="6" stroke-linecap="round"/><circle cx="97" cy="114" r="5" fill="{shell}"/>'
           f'<g class="ar"><path d="M154 92c10 6 18 4 25-4" fill="none" stroke="{shell}" stroke-width="6" stroke-linecap="round"/><circle cx="181" cy="86" r="5.6" fill="{shell}"/><path d="M181 84v-9" stroke="{shell}" stroke-width="5" stroke-linecap="round"/></g>'
           f'<rect x="108" y="80" width="48" height="44" rx="13" fill="{shell}"/><path d="M108 104v7a13 13 0 0 0 13 13h22a13 13 0 0 0 13-13v-7c-10 9-38 9-48 0z" fill="{shade}"/>'
           + "".join(f'<circle cx="{x}" cy="102" r="3.1" fill="{dark}"/>' for x in (122, 132, 142))
           + f'<g class="hd"><path d="M126 74h12v8h-12z" fill="{dark}"/><path d="M133 16l-3-9" stroke="{c["ink3"]}" stroke-width="2.4"/><circle class="lp" cx="129.500" cy="6" r="9" fill="{c["zhu"]}"/><circle cx="129.500" cy="6" r="4.600" fill="#e2563c"/>'
           f'<rect x="77" y="34" width="11" height="24" rx="5" fill="{shade}"/><rect x="176" y="34" width="11" height="24" rx="5" fill="{shade}"/><rect x="77" y="38" width="4" height="16" rx="2" fill="#e2563c"/>'
           f'<rect x="84" y="14" width="96" height="62" rx="19" fill="{shell}"/><path d="M84 54v3a19 19 0 0 0 19 19h58a19 19 0 0 0 19-19v-3c-8 12-20 14-48 14s-40-2-48-14z" fill="{shade}"/>'
           f'<rect x="93" y="22" width="78" height="45" rx="11" fill="{dark}"/><g class="bl"><path d="M108 47a8 7 0 0 1 15 0zM141 47a8 7 0 0 1 15 0z" fill="#fff"/></g>'
           f'<path d="M110 33h11M143 33h11" stroke="#fff" stroke-width="2.600" stroke-linecap="round"/><path d="M122 54q10 8 20 0" fill="none" stroke="#f0b445" stroke-width="3" stroke-linecap="round"/></g></g></g>')
    return css, art, ""


def m_qufeng(c):
    """同一段旋律，走向不动，只挪几个音：原曲 → 日本 → 俄罗斯（挪法取自仓库说明）。"""
    semis = [0, 2, 4, 7, 9]
    shifts = {"原曲": [0] * 5, "日本": [0, -1, 1, 0, -1], "俄罗斯": [0, 0, -1, 0, -1]}
    D, k = 7.5, 5.0
    x0, y0 = 60, 84
    art = f'<g stroke="{c["faint"]}" stroke-opacity=".7">' + "".join(f'<path d="M24 {n(y0 - 2 - i * 11)}H240"/>' for i in range(5)) + "</g>"
    css = ""
    for i, s in enumerate(semis):
        x, y = x0 + i * 38, y0 - s * k
        dy = [-v[i] * k for v in shifts.values()]
        moved = any(dy)
        css += f"@keyframes n{i}{{0%,28%{{transform:none}}34%,61%{{transform:translateY({n(dy[1])}px)}}67%,95%{{transform:translateY({n(dy[2])}px)}}to{{transform:none}}}}.n{i}{{animation:n{i} {D}s cubic-bezier(.4,0,.2,1) infinite}}"
        col = c["zhu"] if moved else c["ink"]
        art += f'<g class="n{i}"><ellipse cx="{x}" cy="{n(y)}" rx="7" ry="5.2" transform="rotate(-18 {x} {n(y)})" fill="{col}"/><path d="M{x + 6.4} {n(y - 1.6)}v-26" stroke="{col}" stroke-width="1.8"/></g>'
    for i, name in enumerate(shifts):
        a, b = [(0, 30), (33, 63), (66, 97)][i]
        fr = f"0%,{b - 2}%{{opacity:1}}{b}%,98%{{opacity:0}}to{{opacity:1}}" if i == 0 else f"0%,{a}%{{opacity:0}}{a + 2}%,{b - 2}%{{opacity:1}}{b}%,to{{opacity:0}}"
        css += f"@keyframes y{i}{{{fr}}}.y{i}{{opacity:{int(i == 0)};animation:y{i} {D}s infinite}}"
        art += f'<g class="y{i}">{text(name, 24, 112, 14, c["zhu"] if i else c["ink3"], "songb")}</g>'
    return css, art, ""


def m_dilixian(c):
    """把整圈的真实海拔弯成一个圈，转过一根固定的光。"""
    d = json.loads((ROOT / "data" / "lat30.json").read_text("utf-8"))
    terr, t0, t1 = d["terrain"], .3, 238.5
    cx, cy, r = 132, 62, 34
    N, j, ring = 260, 0, []
    for i in range(N):
        a, b = t0 + (t1 - t0) * i / N, t0 + (t1 - t0) * (i + 1) / N
        v = [s for t, s in terr if a <= t < b]
        j = (max(v) if v and max(v) > 0 else min(v)) if v else j
        ang = -math.pi / 2 - 2 * math.pi * i / N
        rr = r + j * (.72 if j > 0 else .5)
        ring.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    css = f"@keyframes ro{{to{{transform:rotate(360deg)}}}}.ro{{transform-origin:{cx}px {cy}px;animation:ro 40s linear infinite}}@keyframes gl{{0%,to{{opacity:.55}}50%{{opacity:1}}}}.gl{{animation:gl 1.25s ease-in-out infinite}}"
    art = (f'<circle cx="{cx}" cy="{cy}" r="{r - 9}" fill="{c["shi"]}" fill-opacity=".14"/>'
           f'<g class="ro"><path d="{poly(ring, True)}" fill="{c["dai"]}" fill-opacity=".16" stroke="{c["dai"]}" stroke-width="1.5" stroke-linejoin="round"/></g><circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{c["ink4"]}" stroke-opacity=".5" stroke-dasharray="2 4"/>'
           f'<path d="M{cx} 4V{cy - 18}" stroke="{c["ochre"]}" stroke-width="1.6"/><circle class="gl" cx="{cx}" cy="{cy - r - 6}" r="5" fill="{c["zhu"]}"/>'
           + text("30°N", cx, cy + 5, 14, c["ink2"], "mono", "middle"))
    return css, art, ""


def m_face(c):
    """照片一张张切，眼睛钉在同一个位置。"""
    ex, ey, gap = 132, 54, 15
    poses = [(-7, 1.0, "#c9a78a", c["dai"]), (5, 1.16, "#d8b79b", c["ochre"]), (-3, .88, "#bd9778", c["shi"]), (9, 1.05, "#cfae92", c["moss"])]
    D, css, art = 2.4, "", ""
    for i, (rot, k, skin, bg) in enumerate(poses):
        a, b = i * 25, i * 25 + 25
        fr = f"0%,{b - .01}%{{opacity:1}}{b}%,to{{opacity:0}}" if i == 0 else f"0%,{a - .01}%{{opacity:0}}{a}%,{b - .01}%{{opacity:1}}{b}%,to{{opacity:0}}"
        css += f"@keyframes f{i}{{{fr}}}.f{i}{{opacity:{int(i == 0)};animation:f{i} {D}s infinite}}"
        hair = ["M-25 -8C-28 -38 28 -40 25 -6C18 -20 -8 -24 -25 -8Z", "M-26 0C-32 -40 30 -42 27 2C20 -16 4 -22 -14 -20C-20 -14 -24 -8 -26 0Z", "M-25 -6C-24 -36 26 -38 25 -8C10 -16 -12 -18 -25 -6Z", "M-27 6C-34 -42 34 -42 27 8C24 -12 14 -20 0 -20C-14 -20 -24 -12 -27 6Z"][i]
        art += (f'<g class="f{i}"><g transform="rotate({rot} {ex} {ey})"><rect x="{n(ex - 58 * k)}" y="{n(ey - 44 * k)}" width="{n(116 * k)}" height="{n(98 * k)}" rx="4" fill="{bg}" fill-opacity=".34" stroke="{c["raised"]}" stroke-width="3"/>'
                f'<g transform="translate({ex} {ey}) rotate({-rot * .4:.1f})"><path d="M-34 62C-32 40 32 40 34 62Z" fill="{bg}"/><path d="M-9 26h18v14q-9 7-18 0z" fill="{skin}"/><ellipse cy="6" rx="25" ry="30" fill="{skin}"/><path d="{hair}" fill="#231d1a"/><path d="M-7 23q7 {4 + i} 14 0" fill="none" stroke="#7c3b2e" stroke-width="2" stroke-linecap="round"/></g></g></g>')
    art += (f'<path d="M20 {ey}H{ex - gap - 7}M{ex + gap + 7} {ey}H244" stroke="{c["zhu"]}" stroke-width="1.2" stroke-dasharray="3 3"/>'
            + "".join(f'<circle cx="{ex + s * gap * .75:.1f}" cy="{ey}" r="3" fill="#161211"/><circle cx="{ex + s * gap * .75:.1f}" cy="{ey}" r="7" fill="none" stroke="{c["zhu"]}" stroke-width="1.5"/>' for s in (-1, 1)))
    return css, art, ""


def m_taowa(c):
    """讲 skill 的视频，讲的是它自己：画面里套着画面。"""
    cx, cy, k, D = 132, 62, .62, 7
    fills = [c["dai"], c["raised"], c["ochre"], c["raised"]]
    art = '<g class="z">'
    for i in range(-2, 8):
        s = k ** i
        w, h = 200 * s, 112 * s
        f = [c["dai"], c["card"]][i % 2]
        art += f'<rect x="{n(cx - w / 2, 2)}" y="{n(cy - h / 2, 2)}" width="{n(w, 2)}" height="{n(h, 2)}" rx="{n(10 * s, 2)}" fill="{f}" stroke="{c["zhu"] if i % 2 else c["ink4"]}" stroke-width="{n(1.8 * s, 2)}"/>'
    css = f"@keyframes z{{to{{transform:scale({n(1 / k ** 2, 4)})}}}}.z{{transform-origin:{cx}px {cy}px;animation:z {D}s linear infinite}}"
    art += f'</g><circle cx="{cx}" cy="{cy}" r="15" fill="{c["zhu"]}"/><path d="M{cx - 4.500} {cy - 7.500}l12 7.500-12 7.500z" fill="{c["onseal"]}"/>'
    return css, f'<g clip-path="url(#m)">{art}</g>', f'<clipPath id="m"><rect width="{CW}" height="{MH}"/></clipPath>'


def m_juzu(c):
    """场记板一拍，七个工种依次开工。"""
    D = 7
    css = f"@keyframes cl{{0%,3%{{transform:rotate(-24deg)}}6%{{transform:rotate(0)}}8%{{transform:rotate(-3deg)}}10%,90%{{transform:rotate(0)}}to{{transform:rotate(-24deg)}}}}.cl{{transform:rotate(-14deg);transform-origin:36px 44px;animation:cl {D}s infinite}}"
    stripes = lambda y, d: "".join(f'<path d="M{36 + i * 24} {y}h12l{d} 12h-12z" fill="{c["raised"]}"/>' for i in range(4))
    art = (f'<rect x="32" y="46" width="104" height="60" rx="5" fill="{c["ink2"]}"/><path d="M42 74h84M42 90h54" stroke="{c["raised"]}" stroke-opacity=".45" stroke-width="2"/>'
           f'<g class="cl"><rect x="32" y="31" width="104" height="14" rx="3" fill="{c["ink2"]}"/>{stripes(32, 7)}</g>')
    crew = ["编剧", "配音", "作曲", "导演", "拟音", "剪辑", "宣发"]
    for i, w in enumerate(crew):
        x, y, on = 158 + i % 2 * 44, 30 + i // 2 * 24, 10 + i * 10
        css += f"@keyframes w{i}{{0%,{on}%{{opacity:0}}{on + 3}%,92%{{opacity:1}}to{{opacity:0}}}}.w{i}{{animation:w{i} {D}s infinite}}"
        art += f'<rect x="{x - 4}" y="{y - 13}" width="38" height="19" rx="4" fill="none" stroke="{c["faint"]}"/>' + text(w, x + 15, y + 1, 12.5, c["ink4"], "song", "middle")
        art += f'<g class="w{i}"><rect x="{x - 4}" y="{y - 13}" width="38" height="19" rx="4" fill="{c["zhu"]}"/>{text(w, x + 15, y + 1, 12.5, c["onseal"], "songb", "middle")}</g>'
    return css, art, ""


def m_duihua(c):
    """一句句「不对」飞进文件夹，变成说明书里的一条条规则。"""
    D = 6
    css, art, ghosts = "", "", ""
    for i, (w, t) in enumerate([("不对", 0), ("再改", 1), ("好", 2)]):
        y = 26 + i * 32
        on = 8 + i * 22
        ww = 26 + len(w) * 14
        css += (f"@keyframes b{i}{{0%,{on}%{{transform:none;opacity:1}}{on + 13}%{{transform:translate({150 - i * 6}px,{60 - y + 6}px) scale(.3);opacity:0}}94%{{transform:none;opacity:0}}to{{opacity:1}}}}.b{i}{{transform-origin:{30 + ww / 2}px {y}px;animation:b{i} {D}s cubic-bezier(.5,0,.3,1) infinite}}"
                f"@keyframes q{i}{{0%,{on + 10}%{{transform:scaleX(0)}}{on + 17}%,94%{{transform:scaleX(1)}}to{{transform:scaleX(1);opacity:0}}}}.q{i}{{transform-origin:174px 0;animation:q{i} {D}s infinite}}")
        col = c["moss"] if i == 2 else c["zhu"]
        shape = f'M30 {y - 12}h{ww - 12}a8 8 0 0 1 8 8v8a8 8 0 0 1-8 8h-{ww - 20}l-9 7 1-8a8 8 0 0 1-0-7v-8a8 8 0 0 1 8-8z'
        ghosts += f'<path d="{shape}" fill="none" stroke="{c["faint"]}" stroke-opacity=".6" stroke-dasharray="3 3"/>'
        art += f'<g class="b{i}"><path d="M30 {y - 12}h{ww - 12}a8 8 0 0 1 8 8v8a8 8 0 0 1-8 8h-{ww - 20}l-9 7 1-8a8 8 0 0 1-0-7v-8a8 8 0 0 1 8-8z" fill="{col}"/>{text(w, 30 + (ww - 12) / 2, y + 5, 14, c["onseal"], "songb", "middle")}</g>'
    art = (f'<path d="M156 28h26l7 8h45a5 5 0 0 1 5 5v60a5 5 0 0 1-5 5h-78a5 5 0 0 1-5-5V33a5 5 0 0 1 5-5z" fill="{c["ochre"]}" fill-opacity=".9"/><rect x="164" y="44" width="62" height="56" rx="3" fill="#faf7f0"/>'
           + "".join(f'<rect class="q{i}" x="174" y="{57 + i * 12}" width="{[40, 32, 36][i]}" height="5" rx="2.500" fill="{["#bd3620", "#bd3620", "#52705f"][i]}"/>' for i in range(3)) + ghosts + art)
    return css, art, ""


def banner(repo, name, line, motif, c, where):
    """仓库 README 顶上的横幅：左边是卡片上的那段动画，右边是名字和一句话。"""
    css, art, defs = motif(c)
    w, h = 846, 188
    k = h / MH
    aw = CW * k
    body = (f'<rect width="{n(aw)}" height="{h}" fill="{c["raised"]}"/><svg width="{n(aw)}" height="{h}" viewBox="0 0 {CW} {MH}">{art}</svg><line x1="{n(aw)}" x2="{n(aw)}" y1="0" y2="{h}" stroke="{c["edge"]}"/>'
            + text(name, aw + 38, 88, 46, c["ink"], "songx", track=1)
            + text(line, aw + 40, 126, 17.5, c["ink2"], "song", track=.3)
            + text(repo, aw + 40, 153, 12, c["ink4"], "mono")
            + text(where, w - 22, 28, 11.5, c["ink4"], "song", "end"))
    return svg(w, h, body, css, f"{name} {repo}：{line}", 12, c["card"], c["edge"], defs)


GROUPS = ["写稿和声音", "画面", "音乐和卡点", "整条流程"]
CARDS = [
    ("renwei", "人味", "帮你把口播稿里的 AI 腔改掉", m_renwei),
    ("kaikou", "开口", "用克隆的声音配旁白，从录音到后期", m_kaikou),
    ("shaguokelong-qwen-tts", "声音克隆傻瓜包", "双击安装，在网页上克隆自己的声音", m_shaguo),
    ("kazi", "卡字", "做讲解动画，动作对上旁白的字", m_kazi),
    ("zhenshi-kaiguan", "真实感开关", "用代码渲染写实的 3D 画面", m_zhenshi),
    ("xiaoka", "小卡", "three.js 做的小机器人，打开网页就能玩", m_xiaoka),
    ("qufeng-huanyou", "曲风环游", "把一段旋律改成八个国家的风格", m_qufeng),
    ("dilixian-zuoqu", "地理线作曲", "用一条纬线上的海拔写曲子，再做成 MV", m_dilixian),
    ("face-aligned-montage", "人脸对齐快剪", "按音乐节拍剪人脸，眼睛位置不动", m_face),
    ("taowa", "套娃", "做介绍 AI skill 的视频，从选题到发布包", m_taowa),
    ("juzu", "剧组", "做 B 站长视频，从写稿到达芬奇出片", m_juzu),
    ("duihua-bian-jineng", "对话变技能", "把一段对话整理成能反复用的 skill", m_duihua),
]


# ---------------------------------------------------------------- 图鉴横幅

def atlas(c, mode, tiles_dir):
    from PIL import Image
    W, H, tw, th, g = 816, 212, 140, 56, 8
    files = [p for p in sorted(tiles_dir.glob("*.png")) if ".en" not in p.name]
    random.Random(7).shuffle(files)
    defs = ""
    for i, p in enumerate(files):
        b = io.BytesIO()
        Image.open(p).convert("RGB").resize((tw * 2, th * 2), Image.LANCZOS).save(b, "JPEG", quality=62, optimize=True)
        defs += f'<image id="i{i}" width="{tw}" height="{th}" preserveAspectRatio="none" href="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}"/>'
    rows = [list(range(0, 13)), list(range(13, 26)), list(range(26, len(files)))]
    body, css = "", ""
    for r, ids in enumerate(rows):
        span = len(ids) * (tw + g)
        one = "".join(f'<use href="#i{i}" x="{k * (tw + g)}"/>' for k, i in enumerate(ids))
        two = "".join(f'<use href="#i{i}" x="{k * (tw + g) + span}"/>' for k, i in enumerate(ids))
        a, b = (0, -span) if r != 1 else (-span, 0)
        css += f"@keyframes m{r}{{from{{transform:translateX({a}px)}}to{{transform:translateX({b}px)}}}}.m{r}{{transform:translateX({a}px);animation:m{r} {60 + r * 14}s linear infinite}}"
        body += f'<g transform="translate(0 {14 + r * (th + g)})"><g class="m{r}">{one}{two}</g></g>'
    defs += f'<linearGradient id="v" x1="0" x2="1"><stop offset="0" stop-color="{c["paper"]}"/><stop offset=".4" stop-color="{c["paper"]}" stop-opacity=".97"/><stop offset=".66" stop-color="{c["paper"]}" stop-opacity=".2"/><stop offset="1" stop-color="{c["paper"]}" stop-opacity="0"/></linearGradient>'
    star = STARS.get("awesome-code-animation")
    body += (f'<rect width="{W}" height="{H}" fill="url(#v)"/>' + text("代码画风图鉴", 30, 84, 42, c["ink"], "songx", track=1)
             + text("用代码做动画的开源项目，按画风分类", 32, 118, 16.5, c["ink2"], "song", track=.5)
             + text("awesome-code-animation", 32, 146, 12.5, c["ink3"], "mono")
             + f'<text class="star" x="32" y="172" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="15" fill="{c["ochre"]}">{"★ " + str(star) if star else ""}</text>')
    return svg(W, H, body, css, "代码画风图鉴 awesome-code-animation：38 种画风的样图从右向左流过", 12, c["paper"], c["edge"], defs)


def main():
    import sys
    only = sys.argv[1:] or None
    (OUT / "banner").mkdir(parents=True, exist_ok=True)
    tiles = ROOT.parent / "awesome-code-animation" / "assets" / "styles"
    for mode, c in INK.items():
        todo = {"hero": lambda: hero(c, mode), **{r: (lambda r=r, a=a, b=b, m=m: card(r, a, b, m, c)) for r, a, b, m in CARDS}}
        if tiles.exists():
            todo["awesome-code-animation"] = lambda: atlas(c, mode, tiles)
        for i, (r, a, b, m) in enumerate(CARDS):
            todo[f"banner/{r}"] = lambda i=i, r=r, a=a, b=b, m=m: banner(r, a, b, m, c, GROUPS[i // 3])
        for name, fn in todo.items():
            if only and name not in only:
                continue
            (OUT / f"{name}-{mode}.svg").write_text(fn(), "utf-8")
    print({p.name: p.stat().st_size // 1024 for p in sorted(OUT.glob("*-light.svg"))})


if __name__ == "__main__":
    main()
