#!/usr/bin/env python3
"""生成「每人一页」的紧凑出招表：招式文字 + 左侧演示小图，A4 单页。"""
import json
import math
import os
from html import escape

from PIL import Image

from shared_content import ROSTER_DESC, guide_body_html, strategy_body_html, modes_html

HERE = os.path.dirname(os.path.abspath(__file__))
THUMB = os.path.join(HERE, "thumbs")
os.makedirs(THUMB, exist_ok=True)

EN = {
    "隆": "RYU", "本田": "E. HONDA", "布兰卡": "BLANKA", "古烈": "GUILE",
    "肯": "KEN", "春丽": "CHUN-LI", "桑吉尔夫": "ZANGIEF", "达尔西姆": "DHALSIM",
    "嘉米": "CAMMY", "卢克": "LUKE", "杰米": "JAMIE", "曼侬": "MANON",
    "金伯莉": "KIMBERLY", "玛丽莎": "MARISA", "莉莉": "LILY", "JP": "JP",
    "韩蛛俐": "JURI", "迪·杰": "DEE JAY",
}
CATS = ["必杀技", "超必杀技", "特殊技", "普通摔投", "通用招式", "辅助连招"]


def norm_mode(m):
    return "经典" if "经典" in m else "现代"


def load_ocr():
    blocks = {}
    for f in sorted(os.listdir(os.path.join(HERE, "ocr"))):
        if not f.endswith(".json"):
            continue
        for b in json.load(open(os.path.join(HERE, "ocr", f), encoding="utf-8")):
            blocks[os.path.basename(b["file"])] = b
    return blocks


def make_thumbs(page, blocks):
    """按招式行切图并裁出左侧演示小图，返回 file -> [thumb,...]。"""
    out = {}
    for name, blk in blocks.items():
        if not name.startswith(f"{page:02d}_"):
            continue
        src = os.path.join(HERE, "img", name)
        img = Image.open(src)
        w, h = img.size
        n = len(blk["moves"])
        if n == 0:
            continue
        paths = []
        rh = h / n
        from PIL import ImageStat
        for i in range(n):
            y0 = int(i * rh) + 5
            y1 = min(int((i + 1) * rh) - 5, h)
            med = ImageStat.Stat(img.crop((15, y0, 50, y1)).convert("L")).median[0]
            x0, x1 = (66, 208) if med < 20 else (10, 178)
            path = os.path.join(THUMB, f"{name[:-4]}_{i}.jpg")
            if not os.path.exists(path):
                img.crop((x0, y0, x1, y1)).save(path, quality=90)
            paths.append(f"thumbs/{name[:-4]}_{i}.jpg")
        out[name] = paths
    return out


FIX_CMD = {
    ("02_07.jpg", "铁炮掌"): "任意▶任意",
    ("02_07.jpg", "大炮"): "↓+任意",
    ("08_10.jpg", "锥钻踢"): "↓+任意",
    ("10_09.jpg", "勇往直前"): "任意",
    ("10_09.jpg", "穿刺者"): "↓+任意",
    ("12_07.jpg", "32圈挥鞭转"): "任意",
    ("15_02.jpg", "墨西哥台风"): "↻+P",
}
DROP_MODE = {6: "现代"}  # 春丽现代页配图误为桑吉尔夫


def norm_cmd(mv, base):
    cmd = (mv.get("cmd") or "").strip()
    if (base, mv.get("name")) in FIX_CMD:
        cmd = FIX_CMD[(base, mv.get("name"))]
    cmd = (cmd.replace("攻击键", "任意").replace("●", "任意")
              .replace("一圈一圈", "↻↻").replace("一圈", "↻").replace("360", "↻"))
    if not cmd:
        cmd = "自动" if "自动" in (mv.get("note") or "") else "任意"
    return cmd


def sw2(cmd, mode):
    if mode == "经典":
        pairs = [("轻P", "Y"), ("中P", "X"), ("重P", "R"),
                 ("轻K", "B"), ("中K", "A"), ("重K", "ZR")]
    else:
        pairs = [("轻P", "Y"), ("中P", "B"), ("重P", "A"),
                 ("轻K", "Y"), ("中K", "B"), ("重K", "A"),
                 ("AUTO", "ZR"), ("SP", "X"), ("DI", "L"), ("DP", "R"),
                 ("轻", "Y"), ("中", "B"), ("重", "A")]
    for a, b in pairs:
        cmd = cmd.replace(a, b)
    return cmd


def build(manifest):
    chars = []
    ocr = load_ocr()
    for c in manifest:
        page = c["page"]
        thumbs = make_thumbs(page, ocr)
        ch = {"page": page, "name": c["name"], "modes": {"经典": [], "现代": []}}
        for m in c["modes"]:
            mode = norm_mode(m["mode"])
            if DROP_MODE.get(page) == mode:
                continue
            for g in m["groups"]:
                for im in g["images"]:
                    base = os.path.basename(im["file"])
                    blk = ocr.get(base)
                    if not blk:
                        print("!! missing ocr", base)
                        continue
                    moves = []
                    for i, mv in enumerate(blk["moves"]):
                        mv = dict(mv)
                        mv["thumb"] = thumbs.get(base, [None] * (i + 1))[i]
                        if mv.get("skip"):
                            continue
                        mv["cmd"] = sw2(norm_cmd(mv, base), mode)
                        moves.append(mv)
                    ch["modes"][mode].append({"cat": g["cat"], "moves": moves})
        apply_chunli(ch)
        chars.append(ch)
    return chars


CHUNLI_MODERN = [
    ("必杀技", [
        ("气功拳", "←蓄+SP", "", "斗气2", "气功拳"),
        ("百裂腿", "N+SP", "", "斗气2", "百裂腿"),
        ("百裂连腿", "SP", "（OD百裂腿后）", "", "百裂腿"),
        ("空中百裂腿", "SP", "（跳跃中）", "斗气2", "空中百裂腿"),
        ("回旋鹤脚踢", "—", "（无简易输入，可用经典指令）", "斗气2", "回旋鹤脚踢"),
        ("霸山踢", "↓+SP", "", "斗气2", "霸山踢"),
        ("天升腿", "→+SP", "", "斗气2", "天升腿"),
    ]),
    ("超必杀技", [
        ("气功拳", "SP+重", "（或搓招）", "SA1", "气功拳"),
        ("空中气功拳", "SP+重", "（跳跃中）", "SA1", "空中气功拳"),
        ("凤翼扇", "←+SP+重", "（或搓招）", "SA2", "凤翼扇"),
        ("苍天乱华", "↓+SP+重", "（生命值25%以下性能提升）", "SA3", "苍天乱华"),
    ]),
    ("特殊技", [
        ("追刺拳", "←或→+中", "", "", "追刺拳"),
        ("发劲", "←+重", "", "", "发劲"),
        ("水莲掌", "↘+重", "", "", "水莲掌"),
        ("翼旋腿", "→+重", "", "", "翼旋腿"),
        ("鹤脚落", "↘+重", "", "", "鹤脚落"),
        ("鹰爪腿", "↓+中", "（跳跃中，最多3次）", "", "鹰爪腿"),
        ("三角跳", "↗", "（跳跃中，版边附近）", "", "三角跳"),
        ("鹰嘴连拳", "重▶重", "（跳跃中）", "", "鹰嘴连拳"),
        ("行云流水", "↓↙←+轻/中/重", "", "", "行云流水"),
        ("兰华", "轻", "（行云流水中）", "", "兰华"),
        ("长蛇打", "中", "（行云流水中）", "", "长蛇打"),
        ("莲掌", "重", "（行云流水中）", "", "莲掌"),
        ("前击", "↓+轻", "（行云流水中）", "", "前击"),
        ("仙风", "↓+中", "（行云流水中）", "", "仙风"),
        ("天空腿", "↓+重", "（行云流水中）", "", "天空腿"),
    ]),
    ("普通摔投", [
        ("虎袭倒", "N或者→+轻+中", "（近距离）", "", "虎袭倒"),
        ("太极扇", "←+轻+中", "（近距离）", "", "太极扇"),
        ("龙星落", "轻+中", "（跳跃中，近距离）", "", "龙星落"),
    ]),
    ("通用招式", [
        ("斗气迸放", "DI", "", "斗气1", "斗气迸放"),
        ("斗气反攻", "→+DI", "（格挡中/斗气招架成功时）", "斗气2", "斗气反攻"),
        ("斗气招架", "DP", "（按住可维持）", "斗气持续", "斗气招架"),
        ("招架斗气冲锋", "→→", "（斗气招架时）", "斗气0.5", "招架斗气冲锋"),
        ("取消斗气冲锋", "→→", "（必杀技取消命中时）", "斗气3", "取消斗气冲锋"),
    ]),
    ("辅助连招", [
        ("辅助连招1", "AUTO+轻▶轻", "", "", None),
        ("辅助连招2", "AUTO+中▶中▶中▶中▶中▶中", "", "", None),
        ("辅助连招3", "AUTO+重▶重▶重▶重▶重▶重", "", "", None),
        ("辅助连招4", "↓+AUTO+轻▶轻▶轻", "", "", None),
    ]),
]


def apply_chunli(ch):
    if ch.get("page") != 6:
        return
    # 从「普通摔投」开始的标题整体错位，按内容归位
    for g in ch["modes"]["经典"]:
        if g["cat"] == "普通摔投":
            g["cat"] = "特殊技"
        elif g["cat"] == "通用招式":
            g["cat"] = "普通摔投"
        elif g["cat"] == "辅助连招":
            g["cat"] = "通用招式"
    name2thumb = {mv["name"]: mv["thumb"] for g in ch["modes"]["经典"] for mv in g["moves"]}
    blocks = []
    for cat, rows in CHUNLI_MODERN:
        moves = []
        for name, cmd, note, cost, tn in rows:
            th = name2thumb.get(tn or name) or "avatars/06.png"
            moves.append({"name": name, "cmd": sw2(cmd, "现代"), "note": note,
                          "cost": cost, "thumb": th})
        blocks.append({"cat": cat, "moves": moves})
    ch["modes"]["现代"] = blocks


def mv_html(mv):
    name = escape(mv.get("name", "").strip())
    cmd = escape(mv.get("cmd", "").strip())
    note = escape(mv.get("note", "").strip())
    cost = mv.get("cost", "").strip().replace("斗气持续消耗", "斗气持续")
    chips = []
    for part in [x.strip() for x in cost.split("+")] if cost else []:
        if not part:
            continue
        if part.startswith("SA"):
            chips.append(f'<span class="cost sa">{escape(part)}</span>')
        else:
            num = part.replace("斗气", "").replace("持续消耗", "持续") or "1"
            chips.append(f'<span class="cost dr">{escape(num)}</span>')
    badge = "".join(chips)
    th = mv.get("thumb")
    thumb = f'<img class="th" src="{th}" alt="">' if th else '<span class="th"></span>'
    sub = (f'<div class="sub"><span class="note">{note}</span>'
           f'<span class="chips">{badge}</span></div>') if (note or badge) else ""
    return (
        f'<div class="mv">{thumb}<div class="tx"><div class="line">'
        f'<span class="nm">{name}</span><span class="cmd">{cmd}</span>'
        f'</div>{sub}</div></div>'
    )


def estimate(blocks):
    """估算一栏需要的高度（em）。"""
    em = 2.6  # 模式标题
    for g in blocks:
        em += 1.9
        for mv in g["moves"]:
            em += 2.72 if mv.get("note") else 2.55
    return em


def col_html(mode_label, blocks, notice=""):
    if not blocks:
        return f'<div class="mode-h">{mode_label}<span>{"CLASSIC" if "经典" in mode_label else "MODERN"}</span></div><div class="notice">{notice}</div>', 2.6
    bycat = {}
    for b in blocks:
        bycat.setdefault(b["cat"], []).extend(b["moves"])
    leg = ("Y轻 X中 R重 · B轻 A中 ZR重" if "经典" in mode_label
           else "Y轻 B中 A重 · X必杀 ZR辅助")
    parts = [f'<div class="mode-h">{mode_label}<span class="keys">{leg}</span></div>']
    for cat in CATS:
        if bycat.get(cat):
            parts.append(f'<div class="cat">{cat}</div>')
            parts.extend(mv_html(mv) for mv in bycat[cat])
    return "".join(parts), estimate(blocks)


def page_html(ch, idx, total, pno=None):
    name = ch["name"]
    notice = ""
    left, hl = col_html("现代（简易）", ch["modes"]["现代"], notice)
    right, hr = col_html("经典（搓招）", ch["modes"]["经典"])
    need = max(hl, hr)
    # 可用高度 252mm，1em = fs(pt)*0.3528mm
    fs = 252 / (need * 0.3528)
    fs = max(5.9, min(9.6, fs))
    n = sum(len(g["moves"]) for m in ch["modes"].values() for g in m)
    pno = idx + 2 if pno is None else pno
    return f'''
<section class="page cpage{" dense" if fs < 7.2 else ""}" data-idx="{idx}" style="--fs:{fs:.2f}pt">
  <header class="chead" id="c{idx:02d}">
    <div class="ava"><img src="avatars/{idx:02d}.png" alt=""><b>{idx:02d}</b></div>
    <h1>{escape(name)}</h1>
    <div class="cen">{EN.get(name,"")}</div>
    <div class="cmeta">{n} 招 · Nintendo Switch 2</div>
  </header>
  <div class="cols">
    <div class="col">{left}</div>
    <div class="col">{right}</div>
  </div>
  <div class="runfoot"><span>{escape(name)}</span><span class="pn">{pno}</span><span>共 {total} 页</span></div>
</section>'''


CSS = r'''
:root{--purple:#5b1a8c;--deep:#241038;--magenta:#e6007e;--ink:#1b1222}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{font-family:"Noto Sans CJK SC","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
  color:var(--ink);background:#e9e5f0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{position:relative;width:210mm;height:297mm;background:#fff;overflow:hidden;
  padding:10mm 12mm 11mm;margin:0 auto 8mm;box-shadow:0 4mm 12mm rgba(40,20,70,.18);
  page-break-after:always;break-after:page}
.page:last-child{page-break-after:auto;break-after:auto}
.cpage{padding:8.5mm 12mm 9.5mm;display:flex;flex-direction:column}

.chead{display:flex;align-items:center;gap:3.2mm;padding:0 0 2mm;
  border-bottom:.8mm solid var(--deep);position:relative}
.chead:after{content:"";position:absolute;left:0;bottom:-.8mm;width:34mm;height:.8mm;background:var(--magenta)}
.ava{position:relative;width:13mm;height:13mm;flex:none}
.ava img{width:100%;height:100%;object-fit:cover;display:block;
  border:.4mm solid var(--purple);box-shadow:0 1mm 2.5mm rgba(40,20,70,.18)}
.ava b{position:absolute;left:-1mm;bottom:-1mm;width:4.6mm;height:4.6mm;border-radius:50%;
  background:var(--magenta);color:#fff;font-size:5pt;font-weight:700;line-height:1;
  display:flex;align-items:center;justify-content:center;border:.3mm solid #fff}
.chead h1{margin:0;font-size:22pt;line-height:1;letter-spacing:.07em}
.chead h1:before{content:"";display:inline-block;width:1.8mm;height:1.8mm;background:var(--magenta);
  transform:rotate(45deg);margin-right:2.8mm;vertical-align:.8mm}
.cen{font-size:6.8pt;letter-spacing:.18em;color:#8b7c9e}
.cmeta{margin-left:auto;font-size:6.4pt;color:#8b7c9e;letter-spacing:.04em}

.cols{display:grid;grid-template-columns:1fr 1fr;gap:5mm;padding-top:2.6mm;
  flex:1;min-height:0;font-size:var(--fs,8pt)}
.col{min-width:0}
.mode-h{display:flex;justify-content:space-between;align-items:center;height:2.15em;padding:0 .55em;
  color:#fff;border-radius:.22em;background:linear-gradient(100deg,var(--purple),#8a2bc0 65%,var(--magenta));
  font-size:1em;font-weight:700;letter-spacing:.1em}
.mode-h span{font-size:.62em;letter-spacing:.28em;color:rgba(255,255,255,.62);font-weight:500}
.mode-h .keys{font-size:.50em;letter-spacing:.02em;color:rgba(255,255,255,.82);font-weight:600}

.cat{display:flex;align-items:center;gap:.4em;margin:.5em 0 .1em;font-size:.82em;
  font-weight:700;letter-spacing:.08em;color:var(--purple);line-height:1.1}
.cat:before{content:"";width:.28em;height:.95em;background:var(--magenta);flex:none}
.cat:after{content:"";flex:1;height:.05em;background:#e6def0}

.cpage.dense .mv{grid-template-columns:3.0em 1fr;padding:.10em 0 .12em}
.mv{display:grid;grid-template-columns:3.6em 1fr;gap:.45em;align-items:center;
  padding:.14em 0 .16em;border-bottom:.045em dotted #e6ddf1}
.mv:last-child{border-bottom:none}
.cpage.dense .th{width:3.0em;height:1.9em}
.th{width:3.6em;height:2.28em;object-fit:cover;border-radius:.14em;background:#2a0b4a;
  border:.05em solid #ddcdea;display:block}
.tx{min-width:0}
.line{display:flex;align-items:baseline;gap:.35em;line-height:1.15;white-space:nowrap}
.nm{font-size:1em;font-weight:700;color:#231531;overflow:hidden;text-overflow:ellipsis;max-width:56%}
.cmd{font-size:.9em;color:#4a3560;margin-left:auto;letter-spacing:.01em;white-space:nowrap;overflow:hidden}
.sub{display:flex;align-items:baseline;gap:.4em;margin-top:.06em}
.sub .note{flex:1;min-width:0}
.chips{flex:none;display:flex;gap:.22em;align-items:center}
.cost{font-size:.58em;font-weight:700;padding:.03em .3em;border-radius:.2em;
  white-space:nowrap;flex:none;line-height:1.5}
.cost.dr{color:#0a6b3a;background:#dcf7e8}
.cost.dr:before{content:"";display:inline-block;width:.5em;height:.5em;background:#2fbf71;
  transform:rotate(45deg);margin-right:.28em;vertical-align:.02em;border-radius:.05em}
.cost.sa{color:#a0003f;background:#ffe0ea}
.cost.sa:before{content:"";display:inline-block;width:.85em;height:.34em;background:#ff3b6b;
  margin-right:.26em;vertical-align:.06em;border-radius:.05em}
.notice{margin-top:1em;padding:.8em .9em;border:.3mm solid #e6c9dc;border-left:1.2mm solid var(--magenta);
  background:#fff7fb;color:#7a3a5e;font-size:.9em;line-height:1.7}
.note{font-size:.74em;color:#6f5e86;line-height:1.15;overflow:hidden;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}

.gyro-hero{margin-top:3mm;border-radius:1.2mm;overflow:hidden;border:.3mm solid #e0d3ee}
.gyro-hero img{display:block;width:100%}
.gyro-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:2.2mm;margin-top:5mm}
.gcard{border:.3mm solid #e4d9f0;border-top:1.1mm solid var(--magenta);border-radius:.8mm;
  padding:2.4mm 2mm 2.8mm;text-align:center;background:#fbf9fe}
.gcard b{display:block;font-size:10pt;color:var(--purple);letter-spacing:.04em}
.gcard i{display:block;font-style:normal;font-size:6.2pt;letter-spacing:.18em;color:#a08db6;margin:.6mm 0 1.2mm}
.gcard p{margin:0;font-size:7.4pt;color:#4b3d5c}
.gyro-note{margin-top:4mm;padding:3mm 4mm;border-left:1.2mm solid var(--magenta);
  background:#faf7fd;font-size:7.4pt;line-height:1.65;color:#5a4a70}
.gyro-tips{margin-top:6mm}
.gyro-tips h3{margin:0 0 2.5mm;font-size:10pt;color:var(--purple);letter-spacing:.12em}
.tips2{display:grid;grid-template-columns:1fr 1fr;gap:2.5mm 8mm}
.tips2 p{margin:0;font-size:7.6pt;line-height:1.7;color:#4b3d5c}
.tips2 b{color:var(--magenta);margin-right:2mm}
.gyro-compare{margin-top:6mm}
.gyro-compare h3{margin:0 0 2.2mm;font-size:10pt;color:var(--purple);letter-spacing:.12em}
.gyro-compare table{width:100%;border-collapse:collapse;font-size:7.4pt}
.gyro-compare th{background:#f1e9f9;color:var(--purple);font-weight:700;text-align:left;
  padding:1.8mm 2.4mm;border-bottom:.3mm solid #e0d3ee}
.gyro-compare td{padding:1.7mm 2.4mm;border-bottom:.2mm solid #eee7f5;color:#4b3d5c}
.gyro-compare td:first-child{font-weight:700;color:#231531;width:24mm}
.gyro-compare td:nth-child(2){width:52mm}
.btn-pair{display:grid;grid-template-columns:1fr 1fr;gap:4mm;margin-top:2.6mm;align-items:start}
.btn-pair figure{margin:0;text-align:center}
.btn-pair img{display:block;width:100%;margin:0 auto;border-radius:1mm;border:.3mm solid #1c2b4a}
.btn-pair figcaption{font-size:9pt;letter-spacing:.06em;font-weight:700;color:#231531;margin-top:1mm}
.mode-list{margin-top:4mm;border:.3mm solid #e4d9f0;border-left:1.2mm solid var(--magenta);
  border-radius:1mm;padding:3mm 4mm;background:#fbf9fe}
.mode-list h3{margin:0 0 2.2mm;font-size:10.5pt;color:var(--purple);letter-spacing:.08em}
.mode-list ul{margin:0;padding-left:4.5mm}
.mode-list li{font-size:8.6pt;line-height:1.7;color:#4b3d5c;margin-bottom:1.4mm}
.mode-list li:last-child{margin-bottom:0}
.mode-list ul ul{margin:1mm 0 0;padding-left:0;list-style:none}
.mode-list ul ul li{position:relative;padding-left:4mm;margin-bottom:.9mm;color:#6a587f}
.mode-list ul ul li::before{position:absolute;left:1.2mm;content:"·";color:var(--magenta);font-weight:bold}
.mode-list b{color:var(--magenta)}
.mode-list b.subkey{color:var(--purple);font-weight:700}
.keycircle{display:inline-flex;align-items:center;justify-content:center;width:3.4mm;height:3.4mm;border:.25mm solid currentColor;border-radius:50%;font-size:.78em;line-height:1;vertical-align:-.25mm;letter-spacing:0}
.mode-explain{display:grid;grid-template-columns:1fr 1fr;gap:4mm;margin-top:4mm}
.mcard{border:.3mm solid #e4d9f0;border-top:1.1mm solid var(--magenta);border-radius:.8mm;
  padding:2.8mm 3.2mm;background:#fbf9fe}
.mcard h3{margin:0 0 1.8mm;font-size:9pt;color:var(--purple);letter-spacing:.04em}
.mcard h3 span{font-size:5.8pt;letter-spacing:.14em;color:#a08db6;margin-left:2mm;font-weight:500}
.mcard p{margin:0 0 1.3mm;font-size:6.9pt;line-height:1.55;color:#4b3d5c}
.mcard p:last-child{margin-bottom:0}
.mcard ul{margin:0;padding-left:4mm}
.mcard li{font-size:6.9pt;line-height:1.55;color:#4b3d5c;margin-bottom:1mm}
.mcard li:last-child{margin-bottom:0}
.mcard li::marker{color:var(--magenta)}
.mcard b{color:var(--magenta)}
.btn-table{width:100%;border-collapse:collapse;font-size:7.2pt;margin-top:3mm}
.btn-table th{background:#f1e9f9;color:var(--purple);text-align:left;padding:1.6mm 2.4mm;
  border-bottom:.3mm solid #e0d3ee;font-weight:700}
.btn-table td{padding:1.45mm 2.4mm;border-bottom:.2mm solid #eee7f5;color:#4b3d5c}
.btn-table td:first-child{font-weight:700;color:#231531;width:18mm}
.btn-table td:nth-child(2),.btn-table td:nth-child(3){width:78mm}
.g-intro{margin-top:2mm;border-left:1.2mm solid var(--magenta);padding:2.6mm 3.4mm;background:#faf7fd}
.g-intro h3,.g-box h3{margin:0 0 1.8mm;font-size:10pt;color:var(--purple);letter-spacing:.08em}
.g-intro p{margin:0;font-size:8.1pt;line-height:1.8;color:#4b3d5c}
.g-drive{margin-top:3mm}
.g-drive h3 span{font-size:6pt;letter-spacing:.2em;color:#a08db6;margin-left:2mm;font-weight:500}
.g-lead{margin:0 0 1.8mm;font-size:7.8pt;line-height:1.6;color:#4b3d5c}
.drive-grid{display:grid;grid-template-columns:1fr 1fr;gap:5mm}
.drive-grid p{margin:0 0 1.2mm;font-size:7.3pt;line-height:1.5;color:#4b3d5c}
.drive-grid b{color:var(--magenta);margin-right:1.2mm}
.hud-pair{display:grid;grid-template-columns:1fr 1fr;gap:2.6mm;margin:0 0 2.2mm}
.hud-pair figure{margin:0}
.hud-pair img{display:block;width:100%;border:.25mm solid #e4d9f0;border-radius:.6mm}
.hud-pair figcaption{margin-top:.7mm;font-size:6.3pt;line-height:1.35;color:#6a587f}
.hud-pair b{color:var(--magenta)}
.g-box{border:.3mm solid #e4d9f0;border-radius:1mm;padding:2.2mm 3mm;background:#fff}
.g-box b{color:var(--magenta)}
.g-note{color:#8b7c9e!important;font-size:6.7pt!important}
.g-h{margin:2.5mm 0 1.8mm;font-size:11pt;color:var(--purple);letter-spacing:.1em;
  border-bottom:.5mm solid var(--purple);padding-bottom:1.2mm}
.gwrap{zoom:var(--gz,1)}
.g-gloss{columns:2;column-gap:8mm}
.g-gloss p{margin:0 0 0.42mm;font-size:7pt;line-height:1.45;color:#4b3d5c;break-inside:avoid}
.g-gloss b{color:var(--magenta);margin-right:2mm}

/* ---------- 实战策略 ---------- */
.swrap{zoom:var(--sz,1)}
.s-lead{margin-top:2mm;padding:2.8mm 4mm;border-left:1.4mm solid var(--magenta);
  background:#faf7fd;font-size:9pt;line-height:1.7;color:#4b3d5c}
.s-lead b{color:var(--magenta);margin-right:2mm}
.s-grid{display:grid;grid-template-columns:1fr 1fr;gap:4mm 6mm;margin-top:4mm}
.s-card{border:.3mm solid #e4d9f0;border-top:1.2mm solid var(--magenta);
  border-radius:1mm;padding:3.4mm 3.8mm;background:#fbf9fe}
.s-card h3{display:flex;align-items:baseline;gap:2mm;margin:0 0 2.2mm;
  font-size:10.5pt;color:var(--purple);letter-spacing:.05em}
.s-card h3 span{display:inline-flex;align-items:center;justify-content:center;
  width:5.2mm;height:5.2mm;border-radius:50%;background:var(--magenta);
  color:#fff;font-size:7.6pt;font-weight:700;flex:none}
.s-card p{margin:0 0 1.7mm;font-size:8.5pt;line-height:1.66;color:#4b3d5c}
.s-card p:last-child{margin-bottom:0}
.s-card p b{color:var(--magenta);margin-right:1.4mm}
.s-order{display:flex;gap:3mm;align-items:baseline;margin-top:4.2mm;
  border-top:.5mm solid var(--purple);padding-top:2.6mm;
  font-size:8.5pt;line-height:1.65;color:#4b3d5c}
.s-order b{color:var(--magenta);flex:none;letter-spacing:.04em}
.s-drill{margin-top:3.6mm;border:.3mm solid #e4d9f0;border-left:1.4mm solid var(--magenta);
  border-radius:1mm;padding:3mm 3.8mm;background:#fff}
.s-drill-h{display:flex;align-items:baseline;gap:2mm;margin-bottom:2mm}
.s-drill-h b{font-size:10pt;color:var(--purple);letter-spacing:.06em}
.s-drill-h span{font-size:6pt;letter-spacing:.2em;color:#a08db6}
.s-drill-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm}
.s-drill-grid p{margin:0;font-size:7.9pt;line-height:1.55;color:#4b3d5c}
.s-drill-grid i{display:block;font-style:normal;font-size:6.2pt;font-weight:700;
  color:var(--magenta);letter-spacing:.1em;margin-bottom:.6mm}
.s-drill-grid b{color:var(--purple);margin-right:1mm}
.s-attacks{margin-top:3.6mm;border:.3mm solid #e4d9f0;border-left:1.4mm solid var(--magenta);
  border-radius:1mm;padding:3mm 3.8mm;background:#fbf9fe}
.s-attacks-h{display:flex;align-items:baseline;gap:2mm;margin-bottom:2mm}
.s-attacks-h b{font-size:10pt;color:var(--purple);letter-spacing:.06em}
.s-attacks-h span{font-size:6pt;letter-spacing:.2em;color:#a08db6}
.s-attacks-h em{font-style:normal;font-size:6pt;color:#a08db6;margin-left:auto;letter-spacing:.08em}
.s-attacks-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:3mm}
.s-attacks-grid p{margin:0;font-size:7.9pt;line-height:1.55;color:#4b3d5c}
.s-attacks-grid i{display:block;font-style:normal;font-size:6.2pt;font-weight:700;
  color:var(--magenta);letter-spacing:.1em;margin-bottom:.6mm}
.s-attacks-grid b{color:var(--purple);margin-right:1mm}
.s-attacks-tip{margin:2mm 0 0;padding-top:1.6mm;border-top:.3mm dotted #e4d9f0;font-size:7.6pt;line-height:1.55;color:#4b3d5c}
.s-attacks-tip b{color:var(--magenta);margin-right:1.6mm}
.runfoot{position:absolute;left:12mm;right:12mm;bottom:4mm;display:flex;justify-content:space-between;
  align-items:center;font-size:6pt;letter-spacing:.15em;color:#ab9dbb;
  border-top:.2mm solid #eee7f5;padding-top:1.2mm}
.runfoot .pn{font-size:7.2pt;font-weight:700;color:var(--purple);letter-spacing:.04em}

/* 封面 / 目录 */
.cover{background:#2a0b4a;color:#fff;padding:0}
.cover-bg{position:absolute;inset:0;background:
  radial-gradient(120% 80% at 85% 8%,rgba(230,0,126,.5),transparent 60%),
  radial-gradient(90% 70% at 5% 100%,rgba(0,200,255,.35),transparent 60%),
  linear-gradient(155deg,#3a0d63 0%,#240b3e 45%,#170626 100%)}
.cover-bg:after{content:"";position:absolute;inset:0;background-image:repeating-linear-gradient(115deg,rgba(255,255,255,.05) 0 1px,transparent 1px 9px)}
.cover-main{position:absolute;left:16mm;right:16mm;top:46mm}
.kicker{font-size:9pt;letter-spacing:.4em;color:#ff5fb0;margin:0 0 5mm}
.cover h1{margin:0;font-size:56pt;line-height:1;font-weight:900;display:flex;align-items:baseline;gap:2mm}
.cover h1 em{font-style:normal;font-size:92pt;line-height:.8;color:#ff2f9a;-webkit-text-stroke:.6mm rgba(255,255,255,.85)}
.cover h2{margin:6mm 0 0;font-size:25pt;letter-spacing:.3em}
.cover .sub{margin:4mm 0 0;font-size:10pt;letter-spacing:.15em;color:rgba(255,255,255,.7)}
.cover .chips{list-style:none;display:grid;grid-template-columns:repeat(6,1fr);gap:1.5mm;margin:16mm 0 0;padding:0}
.cover .chips li{display:flex;align-items:center;gap:1mm;border:.3mm solid rgba(255,255,255,.22);
  background:rgba(255,255,255,.05);padding:1.5mm 2mm;border-radius:1mm;font-size:8pt}
.cover .chips b{font-size:6.2pt;color:#ff8ac4}
.cover-art{position:absolute;left:5mm;right:5mm;top:116mm;height:146mm;overflow:hidden;
  background:linear-gradient(180deg,#2a0b4a 0%,#1b0a30 100%);
  -webkit-mask-image:linear-gradient(180deg,transparent 0,#000 2%,#000 98%,transparent 100%);
  mask-image:linear-gradient(180deg,transparent 0,#000 2%,#000 98%,transparent 100%)}
.cover-art img{width:100%;height:100%;object-fit:contain;display:block;opacity:.92;
  filter:saturate(.82) contrast(1.02) brightness(.96)}
.cover-art:after{content:"";position:absolute;inset:0;
  background:linear-gradient(180deg,rgba(42,11,74,.55) 0%,rgba(42,11,74,.06) 6%,rgba(42,11,74,.03) 88%,rgba(23,6,38,.65) 100%)}
.sw2logo{position:absolute;top:29mm;right:16mm;width:27mm;height:auto;opacity:.96;
  filter:drop-shadow(0 1mm 3mm rgba(0,0,0,.35))}

.toc .sec{display:flex;align-items:flex-end;gap:4mm;border-bottom:1.1mm solid var(--purple);padding-bottom:2.5mm;margin-bottom:7mm}
.toc h1{margin:0;font-size:24pt;letter-spacing:.12em}
.toc .sec p{margin:0 0 1mm;font-size:7.6pt;letter-spacing:.32em;color:var(--magenta);font-weight:700}
.toc-grid{display:grid;grid-template-columns:1fr 1fr;gap:0 12mm}
.toc ol{list-style:none;margin:0;padding:0}
.toc li{padding:2.2mm 0;border-bottom:.2mm dotted #d9d2e4}
.toc a{display:flex;align-items:flex-start;gap:2mm;text-decoration:none;color:inherit}
.tno{font-size:7pt;font-weight:700;color:#fff;background:var(--purple);border-radius:.8mm;padding:.6mm 1.5mm;min-width:7.5mm;text-align:center;margin-top:.15mm}
.tinfo{flex:1;min-width:0;display:flex;flex-direction:column}
.tline{display:flex;align-items:baseline;gap:2mm}
.tname{font-size:12pt;font-weight:700}
.tname i{font-style:normal;font-size:6.6pt;letter-spacing:.12em;color:#8b7c9e;margin-left:2mm;font-weight:500}
.tdots{flex:1;border-bottom:.2mm dotted #c9c0d6;transform:translateY(-1mm)}
.tpg{font-size:9.5pt;font-weight:700;color:var(--magenta)}
.tdesc{font-size:6.5pt;line-height:1.4;color:#a89bb8;margin-top:.45mm;letter-spacing:.02em}
.keyicon{display:inline-block;height:3.4mm;width:auto;vertical-align:-.7mm;margin:0 .3mm}
.arrowchip{display:inline-flex;align-items:center;justify-content:center;width:3.8mm;height:3.8mm;border-radius:.8mm;background:#2a0b4a;vertical-align:-.6mm;margin:0 .25mm}
.arrowchip img{width:2.8mm;height:2.8mm;border-radius:0;display:block}
.keycap{display:inline-flex;align-items:center;justify-content:center;height:3.3mm;padding:0 1.1mm;border-radius:.9mm;font-size:5.8pt;font-weight:700;color:#fff;background:#2a2338;border:.25mm solid #7a6b8e;vertical-align:-.55mm;margin:0 .35mm;letter-spacing:.03em;line-height:1}
.keycap.sp{background:#b85a12;border-color:#e09a4a}
.keycap.auto{background:#2a2338;border-color:#8a7aa5;font-size:5.2pt}
.keycap.di{background:#a3295a;border-color:#d45a8a}
.keycap.dp{background:#4b3d8f;border-color:#7a6bc0}
.legend{margin-top:9mm;border:.3mm solid #e2d9ee;border-left:1.6mm solid var(--magenta);padding:5mm 6mm;background:#faf8fd}
.legend h3{margin:0 0 3mm;font-size:9.5pt;letter-spacing:.14em;color:var(--purple)}
.legend p{margin:0 0 1.5mm;font-size:7pt;line-height:1.6;color:#4b3d5c}
.legend b{color:var(--magenta)}

.gyro-cards{display:grid;grid-template-columns:repeat(5,1fr);gap:2.2mm;margin-top:4mm}
.gyro-cards div{border:.3mm solid #e4d9f0;border-top:1mm solid var(--magenta);border-radius:.8mm;
  padding:2.2mm 1.8mm;text-align:center;background:#fbf9fe}
.gyro-cards b{display:block;font-size:9pt;color:var(--purple)}
.gyro-cards i{display:block;font-style:normal;font-size:6pt;letter-spacing:.16em;color:#a08db6;margin:.5mm 0 1mm}
.gyro-cards p{margin:0;font-size:7pt;color:#4b3d5c}
.app-note{margin:3mm 0 0;padding:2.6mm 3.5mm;border-left:1.2mm solid var(--magenta);
  background:#faf7fd;font-size:7.2pt;line-height:1.6;color:#5a4a70}
.gyro-how{margin:2.4mm 0 0;padding:2.4mm 3.5mm;border:.3mm solid #e4d9f0;border-radius:1mm;background:#fff}
.gyro-how b{display:block;font-size:8.5pt;color:var(--purple);margin-bottom:1.2mm;letter-spacing:.06em}
.gyro-how p{margin:0 0 1mm;font-size:7.4pt;line-height:1.55;color:#4b3d5c}
.gyro-table{width:100%;border-collapse:collapse;font-size:7.2pt;margin-top:3.5mm}
.gyro-table th{background:#f1e9f9;color:var(--purple);text-align:left;padding:1.5mm 2.4mm;
  border-bottom:.3mm solid #e0d3ee;font-weight:700}
.gyro-table td{padding:1.4mm 2.4mm;border-bottom:.2mm solid #eee7f5;color:#4b3d5c}
.gyro-table td:first-child{font-weight:700;color:#231531;width:24mm}

@media print{body{background:#fff}.page{margin:0;box-shadow:none}}
@page{size:A4;margin:0}
'''


def cover_html(total):
    chips = "".join(f'<li><b>{i:02d}</b><span>{n}</span></li>' for i, n in enumerate(EN, 1))
    return f'''
<section class="page cover">
  <div class="cover-bg"></div>
  <img class="sw2logo" src="switch/sw2_logo.png" alt="Nintendo Switch 2">
  <div class="cover-art"><img src="cover/roster.png" alt="18 名角色"></div>
  <div class="cover-main">
    <p class="kicker">STREET FIGHTER 6</p>
    <h1><span>街头霸王</span><em>6</em></h1>
    <h2>全角色出招表</h2>
    <p class="sub">Switch 2 按键直读 · 一人一页</p>

  </div>
</section>'''


def toc_html(total):
    names = list(EN)
    half = 9
    out = ['<section class="page toc">', '<div class="sec"><h1>目录</h1><p>CONTENTS</p></div>', '<div class="toc-grid">']
    for ci in range(2):
        out.append("<ol>")
        for j, name in enumerate(names[ci * half:(ci + 1) * half]):
            i = ci * half + j
            out.append(
                f'<li><a href="#c{i+1:02d}"><span class="tno">{i+1:02d}</span><span class="tinfo">'
                f'<span class="tline"><span class="tname">{name}<i>{EN[name]}</i></span>'
                f'<span class="tdots"></span><span class="tpg">{i+7}</span></span>'
                f'<span class="tdesc">{ROSTER_DESC[name]}</span></span></a></li>'
            )
        out.append("</ol>")
    out.append("</div>")
    out.append(f"""
<div class="legend">
  <h3>阅读说明</h3>
  <p><b>记号：</b>方向箭头按顺序输入；<span class="arrowchip"><img src="icons/up.png"></span><span class="arrowchip"><img src="icons/down_white.png"></span><span class="arrowchip"><img src="icons/left.png"></span><span class="arrowchip"><img src="icons/right.png"></span>＝上 / 下 / 左 / 右；白箭头 / 黄键 <img class="keyicon" src="icons/down.png" alt="黄键"> 都是方向；<b>+</b>＝同时按；<b>▶</b>＝连段；<b>或者</b>＝二选一；<img class="keyicon" src="icons/nutral.png" alt="N">＝摇杆回中（不输入方向）；<img class="keyicon" src="icons/charge_left.png" alt="←蓄">＝蓄力；<img class="keyicon" src="icons/fist.png" alt="拳"><img class="keyicon" src="icons/boot.png" alt="脚">＝拳 Y/X/R / 脚 B/A/ZR；<img class="keyicon" src="icons/atk_light.png" alt="轻"><img class="keyicon" src="icons/atk_medium.png" alt="中"><img class="keyicon" src="icons/atk_heavy.png" alt="重">＝轻 / 中 / 重；<img class="keyicon" src="icons/sp.png" alt="SP">＝现代必杀键；<img class="keyicon" src="icons/auto.png" alt="AUTO">＝辅助键；<img class="keyicon" src="icons/any.png" alt="任意键">＝任意攻击键；<b>↻</b>＝整圈；<b>—</b>＝无简易输入；<b>◆</b>＝斗气消耗（<b>0.5</b> 半格，<b>持续</b> 按住消耗）；<b>SA</b>（Super Art）＝超必杀等级。</p>
  <p><b>系统图标：</b><img class="keyicon" src="icons/od.png" alt="OD">＝OD；<img class="keyicon" src="icons/sa.png" alt="SA">＝超必杀；<img class="keyicon" src="icons/hold.png" alt="按住">＝按住；<img class="keyicon" src="icons/release.png" alt="松开">＝松开；<img class="keyicon" src="icons/throw.png" alt="投技">＝投技；<img class="keyicon" src="icons/chain.png" alt="连段">＝连段；<img class="keyicon" src="icons/none.png" alt="无输入">＝无输入。</p>
</div>""")
    out.append("</section>")
    return "".join(out)


def gyro_html(total, pno):
    return f'''
<section class="page gyro">
  <header class="chead">
    <h1>陀螺仪模式</h1>
    <div class="cen">GYRO BATTLE · 派对玩法</div>
    <div class="cmeta">Nintendo Switch 2</div>
  </header>
  <div class="gyro-hero"><img src="gyro/party_pic_cn.png" alt="Switch 2 陀螺仪模式"></div>
  <div class="gyro-cards">
    <div><b>移动</b><i>TILT</i><p>左右倾斜手柄</p></div>
    <div><b>攻击</b><i>SHAKE</i><p>晃动手柄</p></div>
    <div><b>超必杀</b><i>TWIST</i><p>扭转手柄</p></div>
    <div><b>斗气迸放</b><i>PRESS</i><p>按右侧四键</p></div>
    <div><b>斗气招架</b><i>PRESS</i><p>按左侧方向键</p></div>
  </div>
  <p class="app-note">陀螺仪模式是 Nintendo Switch 2 独占派对玩法，动作由体感直接触发，不适用角色指令表；图中按键为单只 Joy-Con 2 横握时的默认布局。资源照常：超必杀仍消耗 SA 槽，斗气技仍消耗斗气槽。</p>
  <div class="gyro-how">
    <b>如何开始与使用</b>
    <p>① 从游戏主菜单进入 Fighting Ground（格斗天地），在派对玩法中选择「陀螺仪对战 Gyro Battle」。</p>
    <p>② 每名玩家只需一只 Joy-Con 2，像拿电视遥控器一样横向握住即可参战（最多 4 人），不需要额外手柄。</p>
    <p>③ 选好角色后开打：平时竖握手柄，左右倾斜＝移动，快速晃动＝普通攻击，快速扭转＝超必杀；体感动作代替按键，动作幅度不用太大。</p>
    <p>④ 想换回按键操作，回到 Fighting Ground 菜单选择经典 / 现代模式即可；下方对照表可用于体感动作与按键操作互相参照。</p>
  </div>
  <table class="gyro-table">
    <tr><th>操作</th><th>陀螺仪模式</th><th>经典 / 现代手柄</th></tr>
    <tr><td>移动</td><td>倾斜手柄</td><td>方向键 / 左摇杆</td></tr>
    <tr><td>攻击</td><td>晃动手柄</td><td>Y / X / R 或 B / A / ZR</td></tr>
    <tr><td>超必杀</td><td>扭转手柄</td><td>方向指令 + 攻击键</td></tr>
    <tr><td>斗气迸放</td><td>按右侧四键</td><td>L（重拳 + 重脚）</td></tr>
    <tr><td>斗气招架</td><td>按左侧方向键</td><td>ZL（中拳 + 中脚）</td></tr>
  </table>
  <div class="runfoot"><span>陀螺仪模式</span><span class="pn">{pno}</span><span>共 {total} 页</span></div>
</section>'''


def guide_html(total, pno):
    return f"""
<section class="page guide">
  <header class="chead" id="guide">
    <h1>基础知识</h1>
    <div class="cen">GUIDE</div>
    <div class="cmeta">入门 / 系统</div>
  </header>
  <div class="gwrap" style="--gz:1">
{guide_body_html()}
  </div>
  <div class="runfoot"><span>基础知识</span><span class="pn">{pno}</span><span>共 {total} 页</span></div>
</section>"""


def strategy_html(total, pno):
    return f"""
<section class="page strategy">
  <header class="chead">
    <h1>实战策略</h1>
    <div class="cen">BATTLE STRATEGY</div>
    <div class="cmeta">新手入门</div>
  </header>
  <div class="swrap" style="--sz:1">
{strategy_body_html()}
  </div>
  <div class="runfoot"><span>实战策略</span><span class="pn">{pno}</span><span>共 {total} 页</span></div>
</section>"""


def buttons_html(total, pno):
    return f"""
<section class="page buttons">
  <header class="chead">
    <h1>Switch 2 按键图</h1>
    <div class="cen">CONTROLLER MAP</div>
    <div class="cmeta">官方默认布局</div>
  </header>
  <div class="btn-pair">
    <figure><img src="switch/buttons_modern.jpg" alt="Switch 2 现代模式按键图">
      <figcaption>现代（简易）· Modern</figcaption></figure>
    <figure><img src="switch/buttons_classic.jpg" alt="Switch 2 经典模式按键图">
      <figcaption>经典（搓招）· Classic</figcaption></figure>
  </div>
{modes_html()}
  <div class="runfoot"><span>Switch 2 按键图</span><span class="pn">{pno}</span><span>共 {total} 页</span></div>
</section>"""


def main():
    import sys
    only = None
    if "--only" in sys.argv:
        only = int(sys.argv[sys.argv.index("--only") + 1])
    manifest = json.load(open(os.path.join(HERE, "moves.json"), encoding="utf-8"))
    chars = build(manifest)
    if only:
        ch = chars[only - 1]
        total = 1
        body = [page_html(ch, only, total, pno=1)]
        out = os.path.join(HERE, f"sf6-{ch['name']}-preview.html")
        title = f"《街头霸王6》{ch['name']} · 出招表"
    else:
        total = 6 + len(chars)
        body = [cover_html(total), toc_html(total), guide_html(total, 3),
                strategy_html(total, 4), buttons_html(total, 5), gyro_html(total, 6)]
        for i, ch in enumerate(chars, 1):
            body.append(page_html(ch, i, total, pno=i + 6))
        out = os.path.join(HERE, "sf6-movelist-1p.html")
        title = "《街头霸王6》出招表 · 一人一页"
    html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{CSS}</style></head><body>{''.join(body)}</body></html>'''
    open(out, "w", encoding="utf-8").write(html)
    print("chars", len(chars), "pages", total, "wrote", out)


if __name__ == "__main__":
    main()
