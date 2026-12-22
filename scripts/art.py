#!/usr/bin/env python3
"""画动画 SVG：主页的主视觉、每个项目的卡片和仓库横幅、图鉴横幅。每张都有昼夜两版（*-light.svg / *-dark.svg）。

用法：
    uv run --with fonttools --with brotli --with pillow python scripts/art.py

名字和说明取自旁边的 skills 仓库（../skills/data/skills.json），两个仓库要放在同一个目录里。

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
    body = (f'<rect width="{CW}" height="{MH}" fill="{c["raised"]}"/><g clip-path="url(#pane)">{art}</g><line x1="0" x2="{CW}" y1="{MH}" y2="{MH}" stroke="{c["edge"]}"/>'
            + text(name, 16, 156, 21, c["ink"], "songb")
            + text(line, 16, 180, 12.6, c["ink3"], "song")
            + text(repo, 16, 199, 9.6, c["ink4"], "mono")
            + f'<text class="star" x="{CW - 16}" y="156" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" fill="{c["ochre"]}">{"★ " + str(star) if star else ""}</text>')
    return svg(CW, CH, body, css, f"{name} {repo}：{line}", 10, c["card"], c["edge"], defs + f'<clipPath id="pane"><rect width="{CW}" height="{MH}"/></clipPath>')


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


def m_sichong(c):
    """四条声部依次亮起：人声、配乐、音效、环境声；人声一开口，配乐往下让。"""
    D, x0, x1 = 8, 74, 242
    rnd = random.Random(7)
    cols = [c["zhu"], c["dai"], c["ochre"], c["moss"]]
    ys = [25, 50, 75, 100]
    talk = [(0.08, 0.36), (0.52, 0.86)]
    speaking = lambda t: any(a <= t <= b for a, b in talk)
    N = 56
    shapes = []
    v = m = ""
    for i in range(N):
        t, x = i / (N - 1), x0 + i / (N - 1) * (x1 - x0)
        if speaking(t):
            h = 4 + rnd.random() * 13
            v += f'<rect x="{n(x - .9)}" y="{n(ys[0] - h / 2)}" width="1.8" height="{n(h)}" rx=".9"/>'
        h = (5 if speaking(t) else 13) + rnd.random() * 2.5
        m += f'<rect x="{n(x - 1.1)}" y="{n(ys[1] - h / 2)}" width="2.2" height="{n(h)}" rx="1.1"/>'
    shapes += [v, m]
    shapes.append("".join(f'<path d="M{n(x0 + t * (x1 - x0))} {ys[2] - 10}l3 8 13 2-13 2-3 8-2-10z"/>' for t in (.03, .43, .47, .9)))
    up = [(x0 + k / 40 * (x1 - x0), ys[3] - 3.4 - 1.6 * math.sin(k * .9) - rnd.random()) for k in range(41)]
    shapes.append(f'<path d="{poly(up + [(x, 2 * ys[3] - y) for x, y in reversed(up)], True)}" fill-opacity=".75"/>')
    css, art = "", ""
    for i, (name, s) in enumerate(zip(["人声", "配乐", "音效", "环境声"], shapes)):
        on = 3 + i * 9
        css += f"@keyframes r{i}{{0%,{on}%{{opacity:.16}}{on + 4}%,94%{{opacity:1}}to{{opacity:.16}}}}.r{i}{{animation:r{i} {D}s infinite}}"
        art += f'<g class="r{i}" fill="{cols[i]}">{text(name, 62, ys[i] + 4.4, 12.5, cols[i], "songb", "end")}{s}</g>'
    css += f"@keyframes h{{0%,34%{{transform:translateX({x0}px);opacity:0}}37%{{opacity:1}}92%{{transform:translateX({x1}px);opacity:1}}95%,to{{transform:translateX({x1}px);opacity:0}}}}.h{{transform:translateX({x0 + 96}px);animation:h {D}s linear infinite}}"
    art += f'<path class="h" d="M0 12V113" stroke="{c["ink2"]}" stroke-width="1.4"/>'
    return css, art, ""


def m_tangdou(c):
    """果蝇从窗口边上走过来，停在糖水旁边，吃完再走。"""
    D = 7
    brown, dark, wing = "#a9773f", "#6b4a26", c["card"]
    leg = lambda k, s: f'<path class="{"la" if (k + (s > 0)) % 2 else "lb"}" d="M{4 - k * 7} {s * 5}l{7 - k * 7} {s * 9} {3 - k * 3} {s * 7}" fill="none" stroke="{dark}" stroke-width="1.900" stroke-linecap="round" stroke-linejoin="round"/>'
    fly = ("".join(leg(k, s) for k in range(3) for s in (-1, 1))
           + f'<ellipse cx="-13" cy="0" rx="13" ry="7" fill="{c["ochre"]}"/><path d="M-8 -7v14M-14 -7v14M-20 -5v10" stroke="{dark}" stroke-width="2"/>'
           + f'<g fill="{wing}" fill-opacity=".78" stroke="{c["ink4"]}" stroke-width=".8"><ellipse class="wa" cx="-15" cy="-5" rx="17" ry="5.6" transform="rotate(8 -15 -5)"/><ellipse class="wb" cx="-15" cy="5" rx="17" ry="5.6" transform="rotate(-8 -15 5)"/></g>'
           + f'<ellipse cx="3" cy="0" rx="8.500" ry="7.500" fill="{brown}"/><circle cx="13" cy="0" r="5.500" fill="{brown}"/><circle cx="14" cy="-5" r="4" fill="{c["zhu"]}"/><circle cx="14" cy="5" r="4" fill="{c["zhu"]}"/><path d="M18 -1.500l4-2.500M18 1.500l4 2.500" stroke="{dark}" stroke-width="1.200" stroke-linecap="round"/>')
    css = (f"@keyframes w{{0%{{transform:translate(-40px,34px) rotate(22deg)}}18%{{transform:translate(48px,62px) rotate(14deg)}}36%{{transform:translate(150px,76px) rotate(4deg)}}72%{{transform:translate(150px,76px) rotate(4deg)}}76%{{transform:translate(150px,76px) rotate(-24deg)}}to{{transform:translate(310px,4px) rotate(-26deg)}}}}.w{{transform:translate(150px,76px) rotate(4deg);animation:w {D}s linear infinite}}"
           "@keyframes la{0%,to{transform:rotate(-7deg)}50%{transform:rotate(7deg)}}.la{animation:la .28s linear infinite}.lb{animation:la .28s linear -.14s infinite}"
           f"@keyframes s{{0%,38%{{transform:scale(1)}}70%,92%{{transform:scale(0)}}to{{transform:scale(1)}}}}.s{{transform-origin:192px 78px;animation:s {D}s infinite}}"
           f"@keyframes o{{0%,to{{opacity:.35}}50%{{opacity:1}}}}.o{{animation:o 1.750s ease-in-out infinite}}")
    art = (f'<rect x="22" y="16" width="112" height="74" rx="6" fill="{c["card"]}" stroke="{c["faint"]}"/><path d="M22 30h112" stroke="{c["faint"]}"/>'
           + "".join(f'<circle cx="{32 + i * 9}" cy="23" r="2.600" fill="{c[k]}"/>' for i, k in enumerate(["zhu", "ochre", "moss"]))
           + f'<path d="M34 44h62M34 55h80M34 66h48" stroke="{c["wash"]}" stroke-width="4" stroke-linecap="round"/>'
           + f'<circle class="o" cx="192" cy="78" r="15" fill="none" stroke="{c["ochre"]}" stroke-width="1.800" stroke-dasharray="4 4"/><g class="s"><path d="M192 67c5 7 8 10 8 14a8 8 0 0 1-16 0c0-4 3-7 8-14z" fill="{c["dai2"]}"/><path d="M188 81a4 4 0 0 0 3 4" stroke="{c["raised"]}" stroke-width="1.500" fill="none" stroke-linecap="round"/></g>'
           + f'<g class="w">{fly}</g>')
    return css, art, ""


def m_tuotuo(c):
    """热词照字面演：上头就往上蹿，躺平就摊成一片，内卷就原地打滚。"""
    D, cx, by = 7.5, 112, 104
    body, deep, line = "#b7a1f2", "#9a80e0", "#1c1a26"
    words = ["上头", "躺平", "内卷"]
    css = (f"@keyframes b{{0%{{transform:none}}3%{{transform:scale(1.14,.84)}}8%{{transform:translateY(-24px) scale(.9,1.14)}}13%{{transform:scale(1.1,.88)}}18%{{transform:translateY(-20px) scale(.92,1.1)}}23%{{transform:scale(1.08,.9)}}27%,33%{{transform:none}}38%,60%{{transform:scale(1.5,.4)}}64%,67%{{transform:none}}to{{transform:none}}}}.b{{transform-origin:{cx}px {by}px;animation:b {D}s ease-in-out infinite}}"
           f"@keyframes r{{0%,67%{{transform:none}}90%,to{{transform:rotate(1080deg)}}}}.r{{transform-origin:{cx}px {by - 26}px;animation:r {D}s ease-in-out infinite}}"
           f"@keyframes e{{0%,46%,50%,82%,86%,to{{transform:scaleY(1)}}48%,84%{{transform:scaleY(.1)}}}}.e{{transform-origin:{cx}px {by - 27}px;animation:e {D}s infinite}}")
    art = f'<ellipse cx="{cx}" cy="{by + 3}" rx="42" ry="4" fill="{c["ink"]}" opacity=".12"/>'
    art += (f'<g class="b"><g class="r"><path d="M{cx - 38} {by - 8}C{cx - 42} {by - 40} {cx - 20} {by - 56} {cx + 2} {by - 56}C{cx + 28} {by - 56} {cx + 42} {by - 34} {cx + 38} {by - 8}C{cx + 36} {by} {cx + 22} {by} {cx} {by}C{cx - 24} {by} {cx - 36} {by} {cx - 38} {by - 8}z" fill="{body}" stroke="{line}" stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="M{cx - 28} {by - 30}c3-9 10-14 17-16" stroke="#e6dcff" stroke-width="4" stroke-linecap="round" fill="none"/>'
            f'<g class="e"><circle cx="{cx - 9}" cy="{by - 28}" r="10" fill="#fff" stroke="{line}" stroke-width="2.600"/><circle cx="{cx - 7}" cy="{by - 28}" r="4.800" fill="{line}"/><circle cx="{cx + 19}" cy="{by - 31}" r="6.500" fill="#fff" stroke="{line}" stroke-width="2.400"/><circle cx="{cx + 20}" cy="{by - 31}" r="3" fill="{line}"/></g>'
            f'<path d="M{cx} {by - 11}q5 5 10-1" stroke="{line}" stroke-width="2.600" fill="none" stroke-linecap="round"/></g></g>')
    for i, w in enumerate(words):
        a, b = [(0, 30), (33, 63), (66, 97)][i]
        fr = f"0%,{b - 1}%{{opacity:1}}{b}%,98%{{opacity:0}}to{{opacity:1}}" if i == 0 else f"0%,{a}%{{opacity:0}}{a + 1}%,{b - 1}%{{opacity:1}}{b}%,to{{opacity:0}}"
        css += f"@keyframes w{i}{{{fr}}}.w{i}{{opacity:{int(i == 0)};animation:w{i} {D}s infinite}}"
        art += f'<g class="w{i}"><path d="M176 22h50a8 8 0 0 1 8 8v16a8 8 0 0 1-8 8h-42l-12 9 4-10a8 8 0 0 1-8-8V30a8 8 0 0 1 8-8z" fill="{[c["zhu"], c["dai"], c["ochre"]][i]}"/>{text(w, 201, 44, 17, c["onseal"] if i != 1 else c["raised"], "songb", "middle")}</g>'
    return css, art, ""


def m_h3(c):
    """一帧画面从噪点里一步一步显出来，全在自己这台电脑里。"""
    D, x, y, w, h = 7, 30, 20, 142, 80
    rnd = random.Random(3)
    defs = f'<clipPath id="fr"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/></clipPath>'
    pic = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c["ochre"]}" fill-opacity=".32"/><circle cx="{x + 96}" cy="{y + 30}" r="14" fill="{c["zhu"]}"/>'
           f'<path d="M{x} {y + 58}c20-26 34-30 50-14s26-8 40-10 34 8 52 20v26H{x}z" fill="{c["dai"]}" fill-opacity=".55"/><path d="M{x} {y + 70}c30-20 52-10 76-4s44-14 66-8v22H{x}z" fill="{c["dai"]}"/>')
    css, noise, st = "", "", ""
    steps = 5
    for k in range(steps):
        a = 8 + k * 14
        dots = "".join(f'<rect x="{x + rnd.randrange(0, w, 4)}" y="{y + rnd.randrange(0, h, 4)}" width="4" height="4" fill="{rnd.choice([c["ink3"], c["faint"], c["wash"], c["ink4"], c["card"]])}"/>' for _ in range(230))
        css += f"@keyframes n{k}{{0%,{a}%{{opacity:1}}{a + 3}%,95%{{opacity:0}}to{{opacity:1}}}}.n{k}{{opacity:{int(k > 2)};animation:n{k} {D}s infinite}}@keyframes s{k}{{0%,{a}%{{opacity:0}}{a + 3}%,95%{{opacity:1}}to{{opacity:0}}}}.s{k}{{opacity:{int(k < 3)};animation:s{k} {D}s infinite}}"
        noise += f'<g class="n{k}">{dots}</g>'
        yy = 26 + k * 17
        st += f'<circle cx="196" cy="{yy}" r="5" fill="none" stroke="{c["faint"]}" stroke-width="1.400"/><circle class="s{k}" cx="196" cy="{yy}" r="5" fill="{c["zhu"]}"/>' + text(f"{k + 1}/5", 210, yy + 3.8, 10.5, c["ink4"], "mono")
        if k < steps - 1:
            st += f'<path d="M196 {yy + 6}v5" stroke="{c["faint"]}"/>'
    art = f'<g clip-path="url(#fr)">{pic}{noise}</g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="none" stroke="{c["ink4"]}" stroke-width="1.600"/><path d="M{x - 10} {y + h + 8}h{w + 20}l-6 6H{x - 4}z" fill="{c["ink4"]}"/>' + st
    return css, art, defs


def m_biecue(c):
    """消息从四面飞过来，手指一划，已读不回。"""
    D = 6.6
    skin, hair = "#f3cfae", "#26283a"
    bed = (f'<path d="M74 124V92a13 13 0 0 1 13-13h90a13 13 0 0 1 13 13v32z" fill="{c["card"]}" stroke="{c["ink2"]}" stroke-width="1.600"/><circle cx="132" cy="87" r="17" fill="{skin}" stroke="{hair}" stroke-width="1.600"/><path d="M115 85a17 17 0 0 1 34 0c-9-7-25-7-34 0z" fill="{hair}"/>'
           f'<path d="M121 90q3.500 3.500 7 0M136 90q3.500 3.500 7 0" stroke="{hair}" stroke-width="1.700" fill="none" stroke-linecap="round"/><path d="M58 124v-14a9 9 0 0 1 9-9h130a9 9 0 0 1 9 9v14z" fill="#f0b93a" stroke="{c["ink2"]}" stroke-width="1.600"/>')
    css, art, defs = "", "", ""
    msgs = [(28, 26, 54, "在吗", "#fbf5e6", -110, 10), (180, 40, 66, "收到请回", "#dfeaf1", 110, 6), (92, 12, 80, "方便接电话吗", "#f6dcd2", 0, -46)]
    for i, (x, y, w, t, f, dx, dy) in enumerate(msgs):
        a, cut = i * 32, i * 32 + 30
        cx, cy = x + w / 2, y + 11
        k = lambda v: n(v % 100, 2)
        w2 = (cut + 17) % 100
        one = f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="8" fill="{f}" stroke="{c["ink2"]}" stroke-width="1.400"/>' + text(t, cx, y + 15.4, 12, "#1b1d22", "songb", "middle")
        defs += f'<clipPath id="c{i}a"><path d="M{x - 9} {y - 9}H{n(cx + 12)}L{n(cx - 12)} {y + 31}H{x - 9}z"/></clipPath><clipPath id="c{i}b"><path d="M{n(cx + 12)} {y - 9}H{x + w + 9}V{y + 31}H{n(cx - 12)}z"/></clipPath>'
        lead = "0%{" + f"transform:translate({dx}px,{dy}px);opacity:1" + "}" if a == 0 else f"0%,{a}%{{transform:translate({dx}px,{dy}px);opacity:1}}"
        css += (f"@keyframes a{i}{{{lead}{a + 15}%,{cut}%{{transform:none;opacity:1}}{n(cut + .1)}%,to{{transform:none;opacity:0}}}}.a{i}{{{'opacity:0;' if i == 0 else ''}animation:a{i} {D}s cubic-bezier(.2,.7,.4,1) infinite}}"
                f"@keyframes l{i}{{0%,{cut - 4}%{{stroke-dashoffset:64;opacity:1}}{cut + 1}%{{stroke-dashoffset:0;opacity:1}}{cut + 5}%,to{{stroke-dashoffset:0;opacity:0}}}}.l{i}{{stroke-dasharray:64;{'opacity:0;' if i else ''}animation:l{i} {D}s infinite}}")
        for s_, r in (("u", -1), ("v", 1)):
            end = min(cut + 14, 99)
            css += f"@keyframes {s_}{i}{{0%,{cut}%{{transform:none;opacity:0}}{n(cut + .1)}%{{transform:none;opacity:1}}{end}%,to{{transform:translate({15 * r}px,40px) rotate({24 * r}deg);opacity:0}}}}.{s_}{i}{{opacity:0;transform-origin:{n(cx)}px {n(cy)}px;animation:{s_}{i} {D}s ease-in infinite}}"
        art += (f'<g class="a{i}">{one}</g><g class="u{i}"><g clip-path="url(#c{i}a)">{one}</g></g><g class="v{i}"><g clip-path="url(#c{i}b)">{one}</g></g>'
                f'<path class="l{i}" d="M{n(cx + 15)} {y - 14}L{n(cx - 15)} {y + 36}" stroke="{c["zhu"]}" stroke-width="3.400" stroke-linecap="round"/>')
    for i in range(3):
        css += f"@keyframes z{i}{{0%,{10 + i * 14}%{{opacity:0}}{24 + i * 14}%,80%{{opacity:1}}to{{opacity:0}}}}.z{i}{{animation:z{i} 3.300s infinite}}"
        bed += f'<g class="z{i}">{text("z", 154 + i * 8, 78 - i * 7, 10 + i * 2.5, c["ink4"], "italic")}</g>'
    return css, art + bed, defs


def m_shanshui(c):
    """远山一层层晕开，月亮从山后升起来，船在水上慢慢走。"""
    D = 12
    ink, far = c["ink2"], c["ink4"]
    ridge = lambda pts, base: "M" + f"{pts[0][0]} {base}" + "".join(f"L{x} {y}" for x, y in pts) + f"L{pts[-1][0]} {base}z"
    def hill(cx, top, half, base):
        k = [(-1, 0), (-.7, .16), (-.42, .46), (-.2, .82), (0, 1), (.16, .86), (.38, .5), (.68, .2), (1, 0)]
        p = [(cx + a * half, base - b * (base - top)) for a, b in k]
        d = f"M{n(p[0][0])} {n(p[0][1])}"
        for i in range(1, len(p)):
            (x0, y0), (x1, y1) = p[i - 1], p[i]
            d += f"Q{n(x0 + (x1 - x0) * .6)} {n(y0 + (y1 - y0) * .35)} {n(x1)} {n(y1)}"
        return d + "z"
    defs = (f'<linearGradient id="mf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{far}" stop-opacity=".62"/><stop offset="1" stop-color="{far}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="mn" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ink}" stop-opacity=".9"/><stop offset="1" stop-color="{ink}" stop-opacity=".04"/></linearGradient>'
            f'<radialGradient id="gl"><stop offset="0" stop-color="{c["ochre"]}" stop-opacity=".5"/><stop offset="1" stop-color="{c["ochre"]}" stop-opacity="0"/></radialGradient><clipPath id="sk"><rect width="{CW}" height="82"/></clipPath>')
    css = (f"@keyframes mo{{0%{{transform:translateY(46px)}}45%,90%{{transform:none}}to{{transform:translateY(46px)}}}}.mo{{animation:mo {D}s ease-in-out infinite}}"
           f"@keyframes fa{{0%{{opacity:0}}14%,92%{{opacity:1}}to{{opacity:0}}}}.fa{{animation:fa {D}s infinite}}@keyframes ne{{0%,8%{{opacity:0}}26%,92%{{opacity:1}}to{{opacity:0}}}}.ne{{animation:ne {D}s infinite}}"
           f"@keyframes bo{{0%{{transform:translateX(60px)}}to{{transform:translateX(-50px)}}}}.bo{{animation:bo {D}s linear infinite}}"
           f"@keyframes ge{{0%,40%{{transform:translate(-90px,12px);opacity:0}}48%{{opacity:1}}84%{{opacity:1}}94%,to{{transform:translate(70px,-12px);opacity:0}}}}.ge{{animation:ge {D}s linear infinite}}"
           "@keyframes rp{0%,to{opacity:.25}50%{opacity:.7}}" + "".join(f".p{i}{{animation:rp {2 + i * .5}s ease-in-out infinite}}" for i in range(4)))
    geese = "".join(f'<path d="M{150 + i * 9} {30 + abs(i - 2) * 4}q2-3 4 0q2-3 4 0" fill="none" stroke="{ink}" stroke-width="1.300"/>' for i in range(5))
    art = (f'<g clip-path="url(#sk)"><g class="mo"><circle cx="176" cy="34" r="40" fill="url(#gl)"/><circle cx="176" cy="34" r="17" fill="#fbf3dd" stroke="{c["ochre"]}" stroke-opacity=".5"/></g>'
           f'<g class="fa" fill="url(#mf)"><path d="{hill(42, 40, 54, 84)}"/><path d="{hill(118, 34, 60, 84)}"/><path d="{hill(236, 38, 52, 84)}"/></g><g class="ne" fill="url(#mn)"><path d="{hill(78, 26, 46, 84)}"/><path d="{hill(14, 50, 44, 84)}"/><path d="{hill(206, 52, 50, 84)}"/></g></g><g class="ge">{geese}</g>'
           f'<path d="M0 84H{CW}" stroke="{c["faint"]}" stroke-opacity=".7"/>' + "".join(f'<path class="p{i}" d="M{176 - 15 + i * 3} {90 + i * 7}h{30 - i * 6}" stroke="{c["ochre"]}" stroke-width="1.800" stroke-linecap="round"/>' for i in range(4))
           + f'<g class="bo"><path d="M92 103q15 7 32 0l-4 7H97z" fill="{ink}"/><path d="M103 103v-8h9v8" fill="none" stroke="{ink}" stroke-width="1.600"/><circle cx="119" cy="98" r="2.600" fill="{c["zhu"]}"/></g>')
    return css, art, defs


def m_naiwa(c):
    """夜里的池塘，奶蛙守着，莲花亮起来。"""
    D = 8
    rnd = random.Random(11)
    fur, shade, dark = "#e9b93c", "#c4912a", "#17130c"
    defs = ('<linearGradient id="nt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0e1b2c"/><stop offset=".7" stop-color="#1f3d49"/><stop offset="1" stop-color="#152c36"/></linearGradient>'
            '<radialGradient id="lt"><stop offset="0" stop-color="#ffd9b0" stop-opacity=".9"/><stop offset="1" stop-color="#ffb27a" stop-opacity="0"/></radialGradient>')
    css = (f"@keyframes gw{{0%,18%{{opacity:0}}48%,88%{{opacity:1}}to{{opacity:0}}}}.gw{{animation:gw {D}s ease-in-out infinite}}"
           f"@keyframes hd{{0%,20%{{transform:none}}40%,86%{{transform:rotate(7deg)}}to{{transform:none}}}}.hd{{transform-origin:78px 92px;animation:hd {D}s ease-in-out infinite}}"
           f"@keyframes bl{{0%,30%,34%,70%,74%,to{{transform:scaleY(1)}}32%,72%{{transform:scaleY(.1)}}}}.bl{{transform-origin:90px 52px;animation:bl {D}s infinite}}@keyframes tw{{0%,to{{opacity:.3}}50%{{opacity:1}}}}")
    petals = ""
    for i, a in enumerate((-64, 64, -36, 36, 0)):
        css += f"@keyframes t{i}{{0%,18%{{transform:rotate({n(a * .16)}deg) scaleY(.82)}}48%,88%{{transform:rotate({a}deg)}}to{{transform:rotate({n(a * .16)}deg) scaleY(.82)}}}}.t{i}{{transform:rotate({a}deg);transform-origin:186px 92px;animation:t{i} {D}s ease-in-out infinite}}"
        petals += f'<path class="t{i}" d="M186 92c-9-9-9-22 0-32 9 10 9 23 0 32z" fill="{["#e58ba0", "#e58ba0", "#f0a5b4", "#f0a5b4", "#f9c6cf"][i]}" stroke="#b85c74" stroke-width=".8"/>'
    stars = "".join(f'<circle cx="{n(rnd.random() * CW)}" cy="{n(4 + rnd.random() * 48)}" r="{n(.6 + rnd.random() * .9)}" fill="#fff" style="animation:tw {n(2 + rnd.random() * 3)}s {n(-rnd.random() * 4)}s infinite"/>' for _ in range(34))
    art = (f'<rect width="{CW}" height="{MH}" fill="url(#nt)"/>{stars}<path d="M0 92H{CW}V{MH}H0z" fill="#0c2028" fill-opacity=".75"/><circle class="gw" cx="186" cy="78" r="58" fill="url(#lt)"/>'
           f'<ellipse cx="186" cy="95" rx="38" ry="6" fill="#3f7a5b"/><path d="M186 95l34-4" stroke="#0c2028" stroke-width="2"/>{petals}<circle class="gw" cx="186" cy="82" r="5" fill="#fff0c8"/>'
           f'<path class="gw" d="M172 106h28M177 112h18" stroke="#ffc48c" stroke-width="2" stroke-linecap="round" stroke-opacity=".7"/>'
           f'<ellipse cx="74" cy="103" rx="40" ry="6" fill="#345c49"/><g class="hd"><path d="M50 102c-8-24-2-44 8-54 4-12 28-14 36-2 6 8 6 14 3 20 8 14 8 26 3 36z" fill="{fur}"/><path d="M50 102c-5-16-4-30 1-42 0 20 10 34 47 36l2 6z" fill="{shade}" fill-opacity=".6"/>'
           f'<path d="M94 78c8 2 12 6 13 12" stroke="{fur}" stroke-width="8" stroke-linecap="round" fill="none"/><g class="bl"><circle cx="84" cy="52" r="5" fill="#fff"/><circle cx="85.500" cy="52" r="2.900" fill="{dark}"/><circle cx="98" cy="53" r="3.600" fill="#fff"/><circle cx="99" cy="53" r="2.200" fill="{dark}"/></g><path d="M88 63q6 3 11-1" stroke="{dark}" stroke-width="1.700" fill="none" stroke-linecap="round"/></g><path d="M54 103h14M82 103h14" stroke="{shade}" stroke-width="6" stroke-linecap="round"/>')
    return css, art, defs


def m_banhua(c):
    """刻一块板，印一张纸：种子发芽，长出两片叶子。"""
    D = 8
    wood, cut = "#b98a4b", "#f3e3c4"
    def sprout(x, col, leaf):
        return (f'<path d="M{x} 96c-1-14 1-26 0-40" stroke="{col}" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M{x} 58c-10-14-24-16-34-14 6 11 18 18 34 14z" fill="{leaf}"/><path d="M{x} 58c8-16 22-20 33-18-4 12-16 21-33 18z" fill="{leaf}"/>'
                f'<path d="M{x - 1} 57c-9-6-18-9-27-11M{x + 1} 57c8-7 17-12 27-15" stroke="{col}" stroke-width="1.100" fill="none"/><path d="M{x - 8} 98c-1-8 14-9 16-1 8-6 22-8 34-2-10 8-24 9-34 5-5 4-14 4-16-2z" fill="{leaf}"/><path d="M{x + 10} 98c9-3 18-4 27-3" stroke="{col}" stroke-width="1.100" fill="none"/>')
    grain = "".join(f'<path d="M26 {24 + i * 9}c22 {3 if i % 2 else -3} 52 {-3 if i % 2 else 3} 90 0" stroke="#8f6532" stroke-opacity=".45" fill="none"/>' for i in range(10))
    css = (f"@keyframes rl{{0%{{transform:translateX(0);opacity:0}}5%{{opacity:1}}34%{{transform:translateX(100px);opacity:1}}40%,to{{transform:translateX(100px);opacity:0}}}}.rl{{opacity:0;animation:rl {D}s ease-in-out infinite}}"
           f"@keyframes pp{{0%,30%{{transform:translate(-118px,0) rotate(0)}}40%,42%{{transform:translate(-118px,-3px)}}58%,95%{{transform:none}}to{{transform:none;opacity:0}}}}.pp{{animation:pp {D}s cubic-bezier(.5,0,.2,1) infinite}}"
           f"@keyframes bk{{0%,30%{{opacity:0}}31%,95%{{opacity:1}}to{{opacity:0}}}}.bk{{animation:bk {D}s infinite}}@keyframes se{{0%,64%{{transform:scale(1.8);opacity:0}}69%,95%{{transform:none;opacity:1}}to{{opacity:0}}}}.se{{transform-origin:226px 94px;animation:se {D}s infinite}}")
    art = (f'<rect x="22" y="14" width="98" height="98" rx="3" fill="{wood}"/>{grain}{sprout(68, "#7b5526", cut)}<g class="rl"><rect x="18" y="8" width="12" height="110" rx="6" fill="{c["ink2"]}"/><path d="M24 8V2" stroke="{c["ink3"]}" stroke-width="4"/></g>'
           f'<g class="bk"><g class="pp"><rect x="140" y="14" width="98" height="98" rx="1" fill="#faf5e8" stroke="{c["edge"]}"/>'
           + "".join(f'<path d="M{146 + i * 7} 104l{4 + i % 3} {-5 - i % 4}" stroke="#2f5e5a" stroke-opacity=".35" stroke-width="1.200"/>' for i in range(12))
           + sprout(186, "#24302c", "#c98a2e") + f'</g></g><g class="se"><rect x="218" y="86" width="16" height="16" rx="2" fill="#bd3620"/>{text("68", 226, 97.6, 9.5, "#f7ecdc", "mono", "middle")}</g>')
    return css, art, ""


def m_weisuliao(c):
    """一条河，碎塑料顺着水走，有些在弯里停下来。"""
    P = [(-12, 30), (30, 26), (66, 40), (84, 70), (118, 88), (150, 72), (166, 44), (200, 30), (232, 46), (276, 78)]
    def at(u):
        u = u * (len(P) - 1); i = min(int(u), len(P) - 2); t = u - i
        g = lambda k: P[max(0, min(len(P) - 1, k))]
        a, b, d, e = g(i - 1), g(i), g(i + 1), g(i + 2)
        return tuple(.5 * (2 * b[j] + (d[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * d[j] - e[j]) * t * t + (3 * b[j] - a[j] - 3 * d[j] + e[j]) * t ** 3) for j in (0, 1))
    line = [at(k / 60) for k in range(61)]
    rnd = random.Random(5)
    cols = [c["zhu"], c["ochre"], c["shi"], c["moss"]]
    art = (f'<path d="{poly(line)}" fill="none" stroke="{c["dai"]}" stroke-opacity=".22" stroke-width="42" stroke-linejoin="round"/><path d="{poly(line)}" fill="none" stroke="{c["dai"]}" stroke-opacity=".32" stroke-width="29" stroke-linejoin="round"/>'
           f'<path d="{poly(line)}" fill="none" stroke="{c["raised"]}" stroke-opacity=".5" stroke-width="1.400" stroke-dasharray="12 16" class="fl"/>')
    css = "@keyframes fl{to{stroke-dashoffset:-56}}.fl{animation:fl 3.500s linear infinite}"
    lanes = [-9, -3, 4, 10]
    for k, off in enumerate(lanes):
        fr = ""
        for j in range(17):
            x, y = at(j / 16)
            fr += f"{n(j / 16 * 100, 2)}%{{transform:translate({n(x)}px,{n(y + off)}px) rotate({j * 40 * (1 if k % 2 else -1)}deg)}}"
        css += f"@keyframes d{k}{{{fr}}}"
    for i in range(18):
        k, T = i % 4, 9 + (i % 4) * 1.6
        shape = ['<rect x="-3" y="-2" width="6" height="4" rx=".8"', '<path d="M-3 2l3-5 3.500 5z"', '<circle r="2.400"', '<path d="M-5 0q2.500-3 5 0t5 0" fill="none" stroke-width="1.600" stroke-linecap="round"'][i % 4 if i % 5 else 2]
        col = cols[rnd.randrange(4)]
        x, y = at((i * .137) % 1)
        art += f'<g style="transform:translate({n(x)}px,{n(y + lanes[k])}px);animation:d{k} {n(T)}s {n(-T * ((i * .137) % 1), 2)}s linear infinite">{shape} {"stroke" if "stroke-width" in shape else "fill"}="{col}"/></g>'
    for u, off in ((.36, 20), (.38, 17), (.40, 19), (.42, 16.5), (.665, -19), (.69, -17), (.71, -19.5)):
        x, y = at(u)
        art += f'<rect x="{n(x - 2.5)}" y="{n(y + off - 2)}" width="5" height="4" rx=".8" transform="rotate({rnd.randrange(90)} {n(x)} {n(y + off)})" fill="{cols[rnd.randrange(4)]}"/>'
    return css, art, ""


def m_nya(c):
    """一只猫就是一个词：我、水、研究。"""
    css = "@keyframes bl{0%,46%,50%,to{transform:scaleY(1)}48%{transform:scaleY(.1)}}@keyframes tl{0%,to{transform:rotate(-9deg)}50%{transform:rotate(12deg)}}@keyframes ea{0%,60%,70%,to{transform:none}65%{transform:rotate(-9deg)}}"
    art = ""
    cats = [(52, "mi", "我", c["ink2"], 0), (132, "wa", "水", c["dai"], 1), (212, "wimi", "研究", c["zhu"], 2)]
    for x, w, zh, col, i in cats:
        fg = c["raised"]
        css += f".b{i}{{transform-origin:{x}px 42px;animation:bl {4 + i * .7}s {-i * 1.3}s infinite}}.t{i}{{transform-origin:{x + 18}px 78px;animation:tl {2.2 + i * .3}s ease-in-out infinite}}.e{i}{{transform-origin:{x - 14}px 32px;animation:ea {3.5 + i}s infinite}}"
        mark = [f'<circle cx="{x}" cy="68" r="4" fill="{fg}"/>', f'<path d="M{x - 11} 65q5.500-5 11 0t11 0M{x - 11} 73q5.500-5 11 0t11 0" stroke="{fg}" stroke-width="2.200" fill="none" stroke-linecap="round"/>',
                f'<circle cx="{x - 1}" cy="67" r="5.500" fill="none" stroke="{fg}" stroke-width="2.200"/><path d="M{x + 3} 71l6 6" stroke="{fg}" stroke-width="2.600" stroke-linecap="round"/>'][i]
        eyes = [f'<circle cx="{x - 7}" cy="42" r="2.600" fill="{fg}"/><circle cx="{x + 7}" cy="42" r="2.600" fill="{fg}"/>', f'<path d="M{x - 10} 42q3-4 6 0M{x + 4} 42q3-4 6 0" stroke="{fg}" stroke-width="2" fill="none" stroke-linecap="round"/>',
                f'<circle cx="{x - 7}" cy="42" r="4" fill="none" stroke="{fg}" stroke-width="1.800"/><circle cx="{x + 7}" cy="42" r="4" fill="none" stroke="{fg}" stroke-width="1.800"/><path d="M{x - 3} 42h6" stroke="{fg}" stroke-width="1.500"/>'][i]
        art += (f'<path class="t{i}" d="M{x + 16} 80c14 0 16-10 {12 + i} -20" stroke="{col}" stroke-width="5.500" fill="none" stroke-linecap="round"/><path d="M{x - 16} 84c-3-16 2-30 16-30s19 14 16 30z" fill="{col}"/>'
                f'<path class="e{i}" d="M{x - 19} 36l2-18 13 9z" fill="{col}"/><path d="M{x + 19} 36l-2-18-13 9z" fill="{col}"/><ellipse cx="{x}" cy="42" rx="20" ry="16" fill="{col}"/><g class="b{i}">{eyes}</g>'
                f'<path d="M{x - 2} 48.500h4l-2 2.500z" fill="{fg}"/><path d="M{x - 13} 49l-11-1M{x - 13} 52l-10 3M{x + 13} 49l11-1M{x + 13} 52l10 3" stroke="{col}" stroke-width="1.200" stroke-linecap="round"/>{mark}'
                + text(w, x - 2, 103, 14, c["ink"], "italic", "middle") + text(zh, x - 2, 117, 10.5, c["ink4"], "song", "middle"))
    return css, art, ""


def m_hub(c):
    """一抽屉小工具，用哪个就抽哪张。"""
    D = 8
    cols = [c["dai"], c["zhu"], c["ochre"], c["moss"], c["shi"], c["ink3"]]
    names = "味口瓜奏曲线字真脸娃剧技"
    css, art = "", ""
    for i, ch in enumerate(names):
        x, y = 37 + i % 6 * 34, 26 + i // 6 * 44
        a = i * 100 / 12
        css += f"@keyframes k{i}{{0%,{n(a)}%{{transform:none}}{n(a + 2.5)}%,{n(a + 6)}%{{transform:translateY(-7px) rotate(-4deg)}}{n(min(a + 8.3, 100))}%,to{{transform:none}}}}.k{i}{{transform-origin:{x + 14}px {y + 36}px;animation:k{i} {D}s ease-in-out infinite}}"
        art += (f'<rect x="{x}" y="{y}" width="28" height="36" rx="4" fill="none" stroke="{c["faint"]}" stroke-dasharray="3 3"/><g class="k{i}"><rect x="{x}" y="{y}" width="28" height="36" rx="4" fill="{cols[(i * 5 + i // 6) % 6]}"/>'
                + text(ch, x + 14, y + 24, 16, c["raised"], "songb", "middle") + "</g>")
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


# 名字、那句话和分组都在总表仓库的 data/skills.json 里，这里只管画
LIST = json.loads((ROOT.parent / "skills" / "data" / "skills.json").read_text("utf-8"))
_G = {g["key"]: g["name"] for g in LIST["groups"]}
CARDS = [(x["repo"], x["name"], x["line"], _G.get(x.get("group")) or x["where"]) for x in LIST["skills"] + LIST["others"]]
MOTIF = {
    "renwei": m_renwei, "kaikou": m_kaikou, "shaguokelong-qwen-tts": m_shaguo,
    "kazi": m_kazi, "zhenshi-kaiguan": m_zhenshi, "face-aligned-montage": m_face,
    "sichongzou": m_sichong, "qufeng-huanyou": m_qufeng, "dilixian-zuoqu": m_dilixian,
    "taowa": m_taowa, "juzu": m_juzu, "duihua-bian-jineng": m_duihua,
    "xiaoka": m_xiaoka, "tuotuo": m_tuotuo, "tangdou": m_tangdou, "biecuewo": m_biecue, "nyalang": m_nya, "minimax-h3-studio": m_h3,
    "naiwa-beyond": m_naiwa, "zafu68-living-woodblock": m_banhua, "midautumn-shanshui": m_shanshui,
    "microplastic-water-thesis-code": m_weisuliao, "skills": m_hub,
}


# ---------------------------------------------------------------- 图鉴横幅

def atlas(c, mode, tiles_dir, en=False):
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
    body += (f'<rect width="{W}" height="{H}" fill="url(#v)"/>' + (text("Awesome Code", 30, 70, 38, c["ink"], "serif") + text("Animation", 30, 106, 38, c["ink"], "serif") + text("Open-source tools, sorted by visual style", 32, 130, 13.5, c["ink2"], "text") if en else
                text("代码画风图鉴", 30, 84, 42, c["ink"], "songx", track=1) + text("用代码做动画的开源项目，按画风分类", 32, 118, 16.5, c["ink2"], "song", track=.5))
             + text("awesome-code-animation", 32, 146, 12.5, c["ink3"], "mono")
             + f'<text class="star" x="32" y="172" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="15" fill="{c["ochre"]}">{"★ " + str(star) if star else ""}</text>')
    return svg(W, H, body, css, "Awesome Code Animation: thumbnails of 38 visual styles" if en else "代码画风图鉴 awesome-code-animation：38 种画风的样图从右向左流过", 12, c["paper"], c["edge"], defs)


def main():
    import sys
    only = sys.argv[1:] or None
    (OUT / "banner").mkdir(parents=True, exist_ok=True)
    tiles = ROOT.parent / "awesome-code-animation" / "assets" / "styles"
    for mode, c in INK.items():
        todo = {"hero": lambda: hero(c, mode), **{r: (lambda r=r, a=a, b=b: card(r, a, b, MOTIF[r], c)) for r, a, b, _ in CARDS}}
        if tiles.exists():
            todo["awesome-code-animation"] = lambda: atlas(c, mode, tiles)
            todo["awesome-code-animation-en"] = lambda: atlas(c, mode, tiles, en=True)
        for r, a, b, g in CARDS:
            todo[f"banner/{r}"] = lambda r=r, a=a, b=b, g=g: banner(r, a, b, MOTIF[r], c, g)
        for name, fn in todo.items():
            if only and name not in only:
                continue
            (OUT / f"{name}-{mode}.svg").write_text(fn(), "utf-8")
    print({p.name: p.stat().st_size // 1024 for p in sorted(OUT.glob("*-light.svg"))})


if __name__ == "__main__":
    main()
