#!/usr/bin/env python3
"""把整理好的招式数据生成为 A4 精确分页的可打印网页。"""
import json
import os
from html import escape

from PIL import Image

from shared_content import ROSTER_DESC, guide_body_html, strategy_body_html, modes_html

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "moves.json"), encoding="utf-8"))

# 完整版：去掉春丽错配的现代图；裁掉重叠截图造成的重复首行
for _c in DATA:
    if _c["page"] == 6:
        for _m in _c["modes"]:
            if "现代" in _m["mode"]:
                _m["groups"] = []

# 现代模式排在经典之前
for _c in DATA:
    _c["modes"].sort(key=lambda _m: 0 if "现代" in _m["mode"] else 1)

EN = {
    "隆": ("RYU", "波升流"),
    "本田": ("E. HONDA", "相扑"),
    "布兰卡": ("BLANKA", "野性"),
    "古烈": ("GUILE", "军用格斗"),
    "肯": ("KEN", "红莲"),
    "春丽": ("CHUN-LI", "百裂脚"),
    "桑吉尔夫": ("ZANGIEF", "红色旋风"),
    "达尔西姆": ("DHALSIM", "瑜伽"),
    "嘉米": ("CAMMY", "暗杀术"),
    "卢克": ("LUKE", "军队拳击"),
    "杰米": ("JAMIE", "醉拳"),
    "曼侬": ("MANON", "芭蕾柔道"),
    "金伯莉": ("KIMBERLY", "忍术"),
    "玛丽莎": ("MARISA", "古代摔跤"),
    "莉莉": ("LILY", "风之民"),
    "JP": ("JP", "荆棘与传送设置远距离攻防，靠空间控制让对手难以靠近。"),
    "韩蛛俐": ("JURI", "风水引擎"),
    "迪·杰": ("DEE JAY", "打击乐"),
}

# ---- 版面参数（mm） ----
PAGE_W, PAGE_H = 210, 297
PAD_T, PAD_X, PAD_B = 9, 18, 10
HEAD_H, HEAD_GAP = 6, 2.5
CONTENT_TOP = PAD_T + HEAD_H + HEAD_GAP      # 18.5
CONTENT_H = PAGE_H - PAD_B - CONTENT_TOP     # 267.5
COL_W = PAGE_W - 2 * PAD_X                   # 182
PANEL_GAP = 2.0
GROUP_H = 7.2
MODE_H = 12.0
CHAR_H = 21.0
TOC_PAGE = 2
CHAR_START = 7

for c in DATA:
    c["en"], c["tag"] = EN.get(c["name"], (c["name"], ""))
    for m in c["modes"]:
        m["en"] = "CLASSIC" if "经典" in m["mode"] else "MODERN"
        for g in m["groups"]:
            for im in g["images"]:
                p = os.path.join(HERE, im["file"])
                w, h = Image.open(p).size
                im["w"], im["h"] = w, h
                im["mm"] = COL_W * h / w
                im["px_w"], im["px_h"] = w, h


def panel_html(im):
    return (
        f'<figure class="panel" style="height:{im["mm"]:.2f}mm">'
        f'<img src="{im["file"]}" width="{im["w"]}" height="{im["h"]}" '
        f'alt="招式表" loading="lazy"></figure>'
    )


def group_html(g):
    return f'<h3 class="group"><span>{escape(g["cat"])}</span></h3>'


def mode_html(m):
    return (
        f'<div class="mode"><b>{escape(m["mode"])}</b>'
        f'<span>{m["en"]}</span></div>'
    )


def masthead_html(c, idx):
    n_img = sum(len(g["images"]) for m in c["modes"] for g in m["groups"])
    modes = [m["mode"].split("（")[0] for m in c["modes"] if any(g["images"] for g in m["groups"])]
    mode_label = " / ".join(modes)
    return (
        f'<header class="char" id="c{idx:02d}">'
        f'<div class="ava"><img src="avatars/{idx:02d}.png" alt=""><b>{idx:02d}</b></div>'
        '<div class="names">'
        f'<h2>{escape(c["name"])}</h2>'
        f'<p>{c["en"]} <i>/</i> {escape(c["tag"])}</p>'
        '</div>'
        f'<div class="meta"><b>{n_img}</b> 张招式表<br>{mode_label}</div>'
        '</header>'
    )


# ---- 分页 ----
pages = []          # 每页的 html 片段
cur = []
used = 0.0


def new_page():
    global cur, used
    if cur:
        pages.append(cur)
    cur = []
    used = 0.0


def add(block, h, keep_with=None):
    """加入一个块；放不下就翻页。keep_with 为必须同页的块高度。"""
    global cur, used
    if used + h + (keep_with or 0) > CONTENT_H + 0.01 and cur:
        new_page()
    cur.append(block)
    used += h


for idx, c in enumerate(DATA, 1):
    new_page()
    add(masthead_html(c, idx), CHAR_H)
    for m in c["modes"]:
        if not any(g["images"] for g in m["groups"]):
            continue
        next_panel = m["groups"][0]["images"][0]["mm"]
        add(mode_html(m), MODE_H, keep_with=GROUP_H + next_panel + PANEL_GAP)
        for g in m["groups"]:
            # 标题不能单独留在页底：至少跟一张图
            first_panel_h = g["images"][0]["mm"] + PANEL_GAP
            add(group_html(g), GROUP_H, keep_with=first_panel_h)
            for im in g["images"]:
                add(panel_html(im), im["mm"] + PANEL_GAP)

new_page()
TOTAL_PAGES = 6 + len(pages)
char_pages = []
p = TOC_PAGE + 1
for c in DATA:
    char_pages.append(p)
    # 该角色占用的页数由 masthead 所在页重新计算：遍历时已按顺序分页，
    # 这里用下一页角色的起始页反推。
# 重新计算每个角色的起始页：masthead 是每角色新页的第一块
# 上面分页是顺序的，直接扫描页内容不可靠，改为记录标记。
# => 用占位符方案：在 masthead 上加 data 属性后从 HTML 反查。
starts = []
for i, pg in enumerate(pages):
    for blk in pg:
        if blk.startswith('<header class="char"'):
            starts.append(CHAR_START + i)
            break
assert len(starts) == len(DATA), (len(starts), len(DATA))
char_pages = starts


def cover_html():
    chips = "".join(
        f'<li><b>{i:02d}</b><span>{escape(c["name"])}</span></li>'
        for i, c in enumerate(DATA, 1)
    )
    n_tables = sum(len(g["images"]) for c in DATA for m in c["modes"] for g in m["groups"])
    return f'''
<section class="page cover">
  <div class="cover-bg"></div>
  <img class="sw2logo" src="switch/sw2_logo.png" alt="Nintendo Switch 2">
  <div class="cover-top"><span>CAPCOM</span><span>2023</span></div>
  <div class="cover-main">
    <p class="kicker">STREET FIGHTER 6</p>
    <h1><span>街头霸王</span><em>6</em></h1>
    <h2>全角色出招表</h2>
    <p class="sub">Nintendo Switch 2 · 现代（简易）/ 经典（搓招）</p>
  </div>
  <div class="cover-banner"><img src="cover/luke_banner.jpg" alt="Street Fighter 6"></div>
  <p class="cover-cap">18 FIGHTERS · CLASSIC / MODERN · NINTENDO SWITCH 2</p>
  <div class="stats">
    <div><b>18</b><span>可操作角色</span></div>
    <div><b>{n_tables}</b><span>张招式表</span></div>
    <div><b>2</b><span>种操作模式</span></div>
    <div><b>{TOTAL_PAGES}</b><span>A4 打印页</span></div>
  </div>
  <div class="cover-foot">
    <p>完整指令 · 备注说明 · 经典 / 现代 对照</p>
  </div>
</section>'''


TOC_ROWS = 9
half = (len(DATA) + 1) // 2
toc_cols = [DATA[:half], DATA[half:]]
toc_html = ['<section class="page toc">', '<header class="sec-head"><h2>目录</h2><p>CONTENTS</p></header>', '<div class="toc-grid">']
for col in toc_cols:
    toc_html.append('<ol class="toc-col">')
    off = 0 if col is toc_cols[0] else half
    for j, c in enumerate(col):
        i = off + j
        toc_html.append(
            f'<li><a href="#c{i+1:02d}"><span class="tno">{i+1:02d}</span><span class="tinfo">'
            f'<span class="tline"><span class="tname">{escape(c["name"])}<i>{c["en"]}</i></span>'
            f'<span class="tdots"></span>'
            f'<span class="tpage">{char_pages[i]}\u2013{char_pages[i+1]-1 if i+1 < len(DATA) else TOTAL_PAGES}</span></span>'
            f'<span class="tdesc">{escape(ROSTER_DESC[c["name"]])}</span></span></a></li>'
        )
    toc_html.append("</ol>")
toc_html.append("</div>")
toc_html.append(f'''
<div class="legend">
  <h3>阅读说明</h3>
  <div class="legend-cols">
    <div><h4>阅读顺序 / 消耗</h4>
      <p>每行左侧为动作演示，中间为招名 / 指令 / 备注，右侧为消耗。</p>
      <p>指令按顺序输入；<b>+</b> 同时按，<img class="keyicon" src="icons/chain.png" alt="连段"> 连段，<b>或者</b> 二选一，<img class="keyicon" src="icons/none.png" alt="无简易输入"> 无简易输入。</p>
      <p>括号内为发动条件或派生说明。</p>
      <p class="iconline"><img class="keyicon" src="icons/gauge_d.png" alt="斗气消耗"><span>斗气槽消耗格数</span></p>
      <p class="iconline"><img class="keyicon" src="icons/gauge_s.png" alt="SA 消耗"><span>超必杀槽消耗等级</span></p>
      <p class="iconline"><img class="keyicon" src="icons/gauge_d_d.png" alt="持续消耗"><span>持续消耗斗气</span></p>
      <p class="tip"><img class="keyicon" src="icons/nutral.png" alt="N">＝摇杆回中（不输入方向）；<img class="keyicon" src="icons/charge_left.png" alt="←蓄">＝方向键蓄力（长按）。</p>
      <p class="tip"><b>◆0.5</b>＝半格斗气；<b>◆持续</b>＝按住持续消耗。</p></div>
    <div><h4>按键图标</h4>
      <p class="iconline"><img src="icons/fist.png"><img src="icons/boot.png"><span>白色拳头 / 靴子＝任意拳 P（Punch）/ 任意脚 K（Kick）</span></p>
      <p class="iconline"><img src="icons/fist_mid.png"><img src="icons/boot_heavy.png"><span>彩色拳脚 + 轻/中/重＝指定强度的攻击键</span></p>
      <p class="iconline"><img class="keyicon" src="icons/atk_light.png"><img class="keyicon" src="icons/atk_medium.png"><img class="keyicon" src="icons/atk_heavy.png"><span>＝轻 / 中 / 重攻击；</span><img class="keyicon" src="icons/any.png" alt="任意键"><span>任意键</span></p>
      <p class="iconline"><span class="arrowchip"><img src="icons/up.png"></span><span class="arrowchip"><img src="icons/down_white.png"></span><span class="arrowchip"><img src="icons/left.png"></span><span class="arrowchip"><img src="icons/right.png"></span><span>＝上 / 下 / 左 / 右；白箭头 / 黄键 <img class="keyicon" src="icons/down.png" alt="黄键"> 都表示方向</span></p>
      <p class="iconline"><img class="keyicon" src="icons/sp.png" alt="SP"><span>必杀</span><img class="keyicon" src="icons/od.png" alt="OD"><span>OD</span><img class="keyicon" src="icons/sa.png" alt="SA"><span>超必杀</span></p>
      <p class="iconline"><img class="keyicon" src="icons/di.png" alt="DI"><span>迸放</span><img class="keyicon" src="icons/dp.png" alt="DP"><span>招架</span><img class="keyicon" src="icons/auto.png" alt="AUTO"><span>辅助</span></p>
      <p class="iconline"><img class="keyicon" src="icons/hold.png" alt="按住"><span>按住</span><img class="keyicon" src="icons/release.png" alt="松开"><span>松开</span><img class="keyicon" src="icons/throw.png" alt="投技"><span>投技</span><img class="keyicon" src="icons/chain.png" alt="连段"><span>连段</span><img class="keyicon" src="icons/none.png" alt="无输入"><span>无输入</span></p>
      <p class="tip">招式图排版：左侧动作演示，中间招名与指令，右侧消耗。</p></div>
  </div>
</div>
<div class="tips">
  <h3>上手要点</h3>
  <div class="tip3">
    <div><b>斗气槽共用</b><p>Drive 冲击、Drive 招架、Drive 冲刺、超必杀取消与 OD 必杀技都从同一槽扣除，绿色数字即消耗格数。</p></div>
    <div><b>超必杀分级</b><p>超必杀槽按 1 / 2 / 3 级划分，等级越高伤害与演出越长；红色数字表示消耗的等级。</p></div>
    <div><b>现代模式</b><p>ZR（即 AUTO）配合攻击键可打出辅助连招，上手更快，但部分招式的性能与经典模式存在差异。</p></div>
  </div>
</div>''')
toc_html.append("</section>")
toc_page_html = "".join(toc_html)


def guide_page():
    return f"""
<section class="page guidepage">
  <div class="runhead"><span>STREET FIGHTER 6 · NINTENDO SWITCH 2</span><b>基础知识</b></div>
  <div class="app-head"><h2>基础知识</h2><p>入门 / 系统</p></div>
  <div class="gwrap" style="--gz:1">
{guide_body_html()}
  </div>
  <div class="runfoot"><span>基础知识</span><span class="pn">3</span><span>共 {TOTAL_PAGES} 页</span></div>
</section>"""


def strategy_page():
    return f"""
<section class="page apppage strategy-page">
  <div class="runhead"><span>STREET FIGHTER 6 · NINTENDO SWITCH 2</span><b>实战策略</b></div>
  <div class="app-head"><h2>实战策略</h2><p>BATTLE STRATEGY · 新手入门</p></div>
  <div class="swrap" style="--sz:1">
{strategy_body_html()}
  </div>
  <div class="runfoot"><span>实战策略</span><span class="pn">4</span><span>共 {TOTAL_PAGES} 页</span></div>
</section>"""


def buttons_page():
    return f"""
<section class="page apppage">
  <div class="runhead"><span>STREET FIGHTER 6 · NINTENDO SWITCH 2</span><b>按键图</b></div>
  <div class="bhead"><h2>Switch 2 按键图</h2><span class="ben">CONTROLLER MAP</span><span class="bmeta">官方默认布局</span></div>
  <div class="btn-pair">
    <figure><img src="switch/buttons_modern.jpg" alt="Switch 2 现代模式按键图">
      <figcaption>现代（简易）· Modern</figcaption></figure>
    <figure><img src="switch/buttons_classic.jpg" alt="Switch 2 经典模式按键图">
      <figcaption>经典（搓招）· Classic</figcaption></figure>
  </div>
{modes_html()}
  <div class="runfoot"><span>Switch 2 按键图</span><span class="pn">5</span><span>共 {TOTAL_PAGES} 页</span></div>
</section>"""


def gyro_page(pno):
    return f"""
<section class="page apppage gyropage">
  <div class="runhead"><span>STREET FIGHTER 6 · NINTENDO SWITCH 2</span><b>陀螺仪模式</b></div>
  <div class="app-head"><h2>陀螺仪模式</h2><p>GYRO BATTLE · 派对玩法</p></div>
  <div class="gyro-hero"><img src="gyro/party_pic_cn.png" alt="Switch 2 陀螺仪模式"></div>
  <div class="gyro-cards">
    <div><b>移动</b><i>TILT</i><p>左右倾斜手柄</p></div>
    <div><b>攻击</b><i>SHAKE</i><p>晃动手柄</p></div>
    <div><b>超必杀</b><i>TWIST</i><p>扭转手柄</p></div>
    <div><b>斗气迸放</b><i>PRESS</i><p>按右侧四键</p></div>
    <div><b>斗气招架</b><i>PRESS</i><p>按左侧方向键</p></div>
  </div>
  <p class="app-note">陀螺仪模式是 Nintendo Switch 2 独占派对玩法，动作由体感直接触发，不适用角色指令表；图中按键为单只 Joy-Con 2 横握时的默认布局。</p>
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
  <div class="runfoot"><span>陀螺仪模式</span><span class="pn">{pno}</span><span>共 {TOTAL_PAGES} 页</span></div>
</section>"""


def render():
    body = [cover_html(), toc_page_html, guide_page(), strategy_page(),
            buttons_page(), gyro_page(6)]
    for i, blocks in enumerate(pages):
        pno = CHAR_START + i
        # 当前页角色名：向上找最近的 masthead
        name = ""
        for j in range(i, -1, -1):
            for blk in pages[j]:
                if blk.startswith('<header class="char"'):
                    name = blk.split("<h2>")[1].split("</h2>")[0]
                    break
            if name:
                break
        warn = ""
        body.append(
            f'<section class="page">'
            f'<div class="runhead"><span>STREET FIGHTER 6 · 出招表</span><b>{name}</b></div>'
            f'<div class="content">{"".join(blocks)}</div>'
            f'{warn}'
            f'<div class="runfoot"><span>{name}</span><span class="pn">{pno}</span>'
            f'<span>共 {TOTAL_PAGES} 页</span></div>'
            f'</section>'
        )
    return "".join(body)


CSS = r'''
:root{
  --purple:#5b1a8c; --deep:#241038; --ink:#1b1222;
  --magenta:#e6007e; --cyan:#00c8ff; --line:#d9d2e4;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{
  font-family:"Noto Sans CJK SC","Noto Sans SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
  color:var(--ink); background:#e9e5f0; -webkit-print-color-adjust:exact; print-color-adjust:exact;
}
.page{
  position:relative; width:210mm; height:297mm; background:#fff; overflow:hidden;
  padding:9mm 18mm 10mm; margin:0 auto 8mm;
  box-shadow:0 4mm 12mm rgba(40,20,70,.18);
  page-break-after:always; break-after:page;
}
.page:last-child{page-break-after:auto;break-after:auto}

/* ---------- 封面 ---------- */
.cover{padding:0;color:#fff;background:#2a0b4a;overflow:hidden}
.cover-bg{position:absolute;inset:0;
  background:
   radial-gradient(120% 80% at 85% 8%, rgba(230,0,126,.55), transparent 60%),
   radial-gradient(90% 70% at 5% 100%, rgba(0,200,255,.38), transparent 60%),
   linear-gradient(155deg,#3a0d63 0%,#240b3e 45%,#170626 100%);}
.cover-bg:after{content:"";position:absolute;inset:0;
  background-image:repeating-linear-gradient(115deg,rgba(255,255,255,.05) 0 1px,transparent 1px 9px);}
.cover-top{position:absolute;top:12mm;left:16mm;right:16mm;display:flex;justify-content:space-between;
  font-size:7.5pt;letter-spacing:.28em;color:rgba(255,255,255,.55);border-top:.5mm solid rgba(255,255,255,.18);padding-top:2.5mm}
.cover-main{position:absolute;left:16mm;right:16mm;top:36mm}
.kicker{font-size:9pt;letter-spacing:.42em;color:#ff5fb0;margin:0 0 4mm}
.cover h1{margin:0;font-size:58pt;line-height:1;font-weight:900;letter-spacing:.02em;display:flex;align-items:baseline;gap:2mm;text-shadow:0 2mm 6mm rgba(0,0,0,.35)}
.cover h1 em{font-style:normal;font-size:96pt;line-height:.8;color:#ff2f9a;
  -webkit-text-stroke:.6mm rgba(255,255,255,.85);text-shadow:0 0 8mm rgba(255,47,154,.55)}
.cover h2{margin:5mm 0 0;font-size:26pt;letter-spacing:.3em;font-weight:700}
.cover .sub{margin:3mm 0 0;font-size:10.5pt;letter-spacing:.18em;color:rgba(255,255,255,.72)}
.chips{list-style:none;display:grid;grid-template-columns:repeat(6,1fr);gap:1.6mm;margin:24mm 0 0;padding:0}
.chips li{display:flex;align-items:center;gap:1.2mm;border:.3mm solid rgba(255,255,255,.22);
  background:rgba(255,255,255,.05);padding:1.6mm 2mm;border-radius:1mm;font-size:8.4pt}
.chips b{font-size:6.5pt;color:#ff8ac4;font-weight:700}
.ghost{position:absolute;left:16mm;bottom:100mm;font-size:42pt;font-weight:900;letter-spacing:.06em;
  color:transparent;-webkit-text-stroke:.35mm rgba(255,255,255,.17);white-space:nowrap}
.ghost span{margin-left:14mm}
.stats{position:absolute;left:16mm;right:16mm;bottom:30mm;display:grid;grid-template-columns:repeat(4,1fr);
  border-top:.4mm solid rgba(255,255,255,.2);border-bottom:.4mm solid rgba(255,255,255,.2);padding:4mm 0}
.stats div{text-align:center;border-left:.3mm solid rgba(255,255,255,.14)}
.stats div:first-child{border-left:none}
.stats b{display:block;font-size:21pt;line-height:1;color:#fff}
.stats span{font-size:6.8pt;letter-spacing:.16em;color:rgba(255,255,255,.55);display:block;margin-top:1.8mm}
.cover-cap{position:absolute;left:16mm;right:16mm;top:219mm;text-align:center;
  font-size:7pt;letter-spacing:.26em;color:rgba(255,255,255,.55)}
.cover-banner{position:absolute;left:12mm;right:12mm;top:110mm;height:104mm;overflow:hidden;
  border:.5mm solid rgba(230,0,126,.55);box-shadow:0 4mm 16mm rgba(0,0,0,.35)}
.cover-banner img{width:100%;height:100%;object-fit:cover;display:block}
.cover-banner:after{content:"";position:absolute;inset:0;
  background:linear-gradient(180deg,rgba(42,11,74,.28) 0%,rgba(42,11,74,.04) 30%,rgba(23,6,38,.10) 70%,rgba(23,6,38,.45) 100%)}
.cover-foot{position:absolute;left:16mm;right:16mm;bottom:12mm;border-top:.5mm solid rgba(255,255,255,.18);padding-top:3mm}
.cover-foot p{margin:0;font-size:8pt;letter-spacing:.08em;color:rgba(255,255,255,.78)}
.sw2logo{position:absolute;top:26mm;right:16mm;width:27mm;height:auto;opacity:.95;
  filter:drop-shadow(0 1mm 3mm rgba(0,0,0,.35))}

/* ---------- 目录 ---------- */
.toc{padding-top:16mm}
.sec-head{display:flex;align-items:flex-end;gap:4mm;border-bottom:1.2mm solid var(--purple);padding-bottom:2.5mm;margin-bottom:6mm}
.sec-head h2{margin:0;font-size:26pt;line-height:1;letter-spacing:.12em}
.sec-head p{margin:0 0 1mm;font-size:8pt;letter-spacing:.35em;color:var(--magenta);font-weight:700}
.toc-grid{display:grid;grid-template-columns:1fr 1fr;gap:0 10mm}
.toc-col{list-style:none;margin:0;padding:0}
.toc-col li a{display:flex;align-items:flex-start;gap:2mm;text-decoration:none;color:inherit}
.toc-col li{padding:1.45mm 0;border-bottom:.2mm dotted var(--line)}
.tno{font-size:7pt;font-weight:700;color:#fff;background:var(--purple);border-radius:.8mm;
  padding:.6mm 1.4mm;min-width:7mm;text-align:center;margin-top:.15mm}
.tinfo{flex:1;min-width:0;display:flex;flex-direction:column}
.tline{display:flex;align-items:baseline;gap:2mm}
.tname{font-size:11pt;font-weight:700;color:var(--ink)}
.tname i{font-style:normal;font-size:6.6pt;letter-spacing:.12em;color:#8b7c9e;margin-left:1.6mm;font-weight:500}
.tdots{flex:1;border-bottom:.2mm dotted #c9c0d6;transform:translateY(-1.2mm)}
.tpage{font-size:9pt;font-weight:700;color:var(--magenta);font-variant-numeric:tabular-nums}
.tdesc{font-size:6.4pt;line-height:1.4;color:#a89bb8;margin-top:.45mm;letter-spacing:.02em}
.legend{margin-top:9mm;border:.3mm solid var(--line);border-left:1.6mm solid var(--magenta);
  padding:5mm 6mm;background:#faf8fd;border-radius:1mm}
.legend h3{margin:0 0 3mm;font-size:10pt;letter-spacing:.16em;color:var(--purple)}
.legend-cols{display:grid;grid-template-columns:1fr 1fr;gap:8mm}
.legend h4{margin:0 0 1.5mm;font-size:8.6pt;color:var(--magenta);letter-spacing:.06em}
.legend p{margin:0 0 1.6mm;font-size:7.6pt;line-height:1.6;color:#40344f}
.legend .tip{margin-top:2mm;color:#7a6b8d;font-size:7pt}
.dot{display:inline-block;width:2.2mm;height:2.2mm;transform:rotate(45deg);margin-right:1.4mm;vertical-align:-.2mm}
.dot.green{background:#3ddc84}
.dot.red{background:#ff3b6b}
.tips{margin-top:7mm}
.tips h3{margin:0 0 3mm;font-size:10pt;letter-spacing:.16em;color:var(--purple)}
.tip3{display:grid;grid-template-columns:repeat(3,1fr);gap:5mm}
.tip3 div{border-top:.8mm solid var(--purple);padding-top:2.4mm}
.tip3 b{display:block;font-size:8pt;color:var(--magenta);margin-bottom:1mm;letter-spacing:.04em}
.tip3 p{margin:0;font-size:7.1pt;line-height:1.65;color:#4b3d5c}
/* ---------- 正文 ---------- */
.runhead{display:flex;justify-content:space-between;align-items:center;height:6mm;
  border-bottom:.4mm solid var(--purple);font-size:6.6pt;letter-spacing:.2em;color:#8b7c9e}
.runhead b{color:var(--purple);font-size:7.4pt;letter-spacing:.28em}
.content{padding-top:2.5mm}
.runfoot{position:absolute;left:18mm;right:18mm;bottom:5mm;display:flex;justify-content:space-between;
  align-items:center;font-size:6.4pt;letter-spacing:.18em;color:#a99cb8;border-top:.2mm solid #eee7f5;padding-top:1.8mm}
.runfoot .pn{font-size:8pt;font-weight:700;color:var(--purple);letter-spacing:.05em;font-variant-numeric:tabular-nums}

.char{position:relative;height:21mm;margin-bottom:0;padding:1.5mm 0 0 0;border-bottom:.8mm solid var(--deep)}
.char .ava{position:absolute;left:0;top:1mm;width:15mm;height:15mm}
.char .ava img{width:100%;height:100%;object-fit:cover;display:block;
  border:.4mm solid var(--purple);box-shadow:0 1mm 2.5mm rgba(40,20,70,.18)}
.char .ava b{position:absolute;left:-1mm;bottom:-1mm;width:5mm;height:5mm;border-radius:50%;
  background:var(--magenta);color:#fff;font-size:5.4pt;font-weight:700;line-height:1;
  display:flex;align-items:center;justify-content:center;border:.3mm solid #fff}
.char .names{margin-left:18mm}
.char .names h2{margin:0;font-size:24pt;line-height:1;letter-spacing:.1em}
.char .names h2:before{content:"";display:inline-block;width:2mm;height:2mm;background:var(--magenta);
  transform:rotate(45deg);margin-right:3mm;vertical-align:.9mm}
.char .names p{margin:2mm 0 0 6mm;font-size:7.4pt;letter-spacing:.22em;color:#8b7c9e}
.char .names p i{color:var(--magenta);font-style:normal}
.char .meta{position:absolute;right:0;top:4mm;text-align:right;font-size:6.6pt;line-height:1.7;color:#8b7c9e}
.char .meta b{font-size:11pt;color:var(--purple);margin-right:.6mm}

.mode{display:flex;align-items:center;justify-content:space-between;height:8.6mm;margin:1.4mm 0 0;
  padding:0 5mm;color:#fff;border-radius:1mm;
  background:linear-gradient(100deg,var(--purple),#8a2bc0 62%,var(--magenta))}
.mode b{font-size:11pt;letter-spacing:.24em}
.mode span{font-size:7pt;letter-spacing:.4em;color:rgba(255,255,255,.72)}

.group{display:flex;align-items:center;height:5.4mm;margin:1.1mm 0 .5mm;font-size:9.2pt;letter-spacing:.14em}
.group:before{content:"";width:1mm;height:4mm;background:var(--magenta);margin-right:2.6mm;border-radius:.2mm}
.group span{padding-right:3mm;background:#fff}
.group:after{content:"";flex:1;height:.2mm;background:linear-gradient(90deg,#e6def0,transparent)}

.panel{margin:0 0 2.0mm;height:auto;border-radius:1mm;overflow:hidden;break-inside:avoid;
  border:.2mm solid #e3d8ef;box-shadow:0 1mm 2.5mm rgba(60,20,100,.10);background:#2a0b4a}
.panel img{display:block;width:100%;height:100%;object-fit:fill}

/* ---------- 附页：按键图 / 陀螺仪 ---------- */
.apppage{padding-top:9mm}
.guidepage,.strategy-page{padding-left:12mm;padding-right:12mm}
.guidepage .runfoot,.strategy-page .runfoot{left:12mm;right:12mm}
.bhead{display:flex;align-items:baseline;gap:3mm;margin:2mm 0 3mm;
  border-bottom:.8mm solid var(--purple);padding-bottom:2mm}
.bhead h2{margin:0;font-size:19pt;letter-spacing:.06em;line-height:1}
.ben{font-size:7pt;letter-spacing:.2em;color:#8b7c9e}
.bmeta{margin-left:auto;font-size:6.8pt;color:#8b7c9e;letter-spacing:.04em}
.app-head{display:flex;align-items:flex-end;gap:4mm;margin:3mm 0 4mm;
  border-bottom:.8mm solid var(--purple);padding-bottom:2.4mm}
.app-head h2{margin:0;font-size:20pt;letter-spacing:.08em;line-height:1}
.app-head p{margin:0 0 1mm;font-size:7pt;letter-spacing:.2em;color:var(--magenta);font-weight:700}
.btn-pair{display:grid;grid-template-columns:1fr 1fr;gap:4mm;align-items:start}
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
.btn-table td{padding:1.4mm 2.4mm;border-bottom:.2mm solid #eee7f5;color:#4b3d5c}
.btn-table td:first-child{font-weight:700;color:#231531;width:18mm}
.btn-table td:nth-child(2),.btn-table td:nth-child(3){width:78mm}
.iconline{display:flex;align-items:center;gap:1mm}
.iconline img{width:4.4mm;height:4.4mm;border-radius:50%;flex:none}
.iconline img.keyicon{width:auto;height:4.2mm;border-radius:0}
.keyicon{display:inline-block;height:4.0mm;width:auto;vertical-align:-.7mm;margin:0 .3mm}
.arrowchip{display:inline-flex;align-items:center;justify-content:center;width:3.8mm;height:3.8mm;border-radius:.8mm;background:#2a0b4a;vertical-align:-.6mm;margin:0 .25mm}
.arrowchip img{width:2.8mm;height:2.8mm;border-radius:0;display:block}
.keycap{display:inline-flex;align-items:center;justify-content:center;height:3.3mm;padding:0 1.1mm;border-radius:.9mm;font-size:5.8pt;font-weight:700;color:#fff;background:#2a2338;border:.25mm solid #7a6b8e;vertical-align:-.55mm;margin:0 .35mm;letter-spacing:.03em;line-height:1}
.keycap.sp{background:#b85a12;border-color:#e09a4a}
.keycap.auto{background:#2a2338;border-color:#8a7aa5;font-size:5.2pt}
.keycap.di{background:#a3295a;border-color:#d45a8a}
.keycap.dp{background:#4b3d8f;border-color:#7a6bc0}
.iconline span{margin-left:1mm}
.app-note{margin:3mm 0 0;padding:2.6mm 3.5mm;border-left:1.2mm solid var(--magenta);
  background:#faf7fd;font-size:7.2pt;line-height:1.6;color:#5a4a70}
.gyro-how{margin:2.4mm 0 0;padding:2.4mm 3.5mm;border:.3mm solid #e4d9f0;border-radius:1mm;background:#fff}
.gyro-how b{display:block;font-size:8.5pt;color:var(--purple);margin-bottom:1.2mm;letter-spacing:.06em}
.gyro-how p{margin:0 0 1mm;font-size:7.4pt;line-height:1.55;color:#4b3d5c}
.g-intro{margin-top:2mm;border-left:1.2mm solid var(--magenta);padding:2.6mm 3.4mm;background:#faf7fd}
.g-intro h3,.g-box h3{margin:0 0 1.8mm;font-size:10pt;color:var(--purple);letter-spacing:.08em}
.g-intro p{margin:0;font-size:8.1pt;line-height:1.8;color:#4b3d5c}
.g-drive{margin-top:3mm;border:.3mm solid #e4d9f0;border-radius:1mm;padding:2.2mm 3mm;background:#fff}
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
.g-h{margin:2.5mm 0 1.8mm;font-size:11pt;color:var(--purple);letter-spacing:.1em;
  border-bottom:.5mm solid var(--purple);padding-bottom:1.2mm}
.gwrap{zoom:var(--gz,1)}
.g-gloss{columns:2;column-gap:8mm}
.g-gloss p{margin:0 0 0.42mm;font-size:7pt;line-height:1.45;color:#4b3d5c;break-inside:avoid}
.g-gloss b{color:var(--magenta);margin-right:2mm}

/* ---------- 实战策略 ---------- */
.swrap{zoom:var(--sz,1)}
.s-lead{margin-top:1mm;padding:2.8mm 4mm;border-left:1.4mm solid var(--magenta);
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

.gyro-hero{margin-top:2mm;border-radius:1mm;overflow:hidden;border:.3mm solid #e0d3ee}
.gyro-hero img{display:block;width:100%}
.gyro-cards{display:grid;grid-template-columns:repeat(5,1fr);gap:2.2mm;margin-top:4mm}
.gyro-cards div{border:.3mm solid #e4d9f0;border-top:1mm solid var(--magenta);border-radius:.8mm;
  padding:2.2mm 1.8mm;text-align:center;background:#fbf9fe}
.gyro-cards b{display:block;font-size:9pt;color:var(--purple)}
.gyro-cards i{display:block;font-style:normal;font-size:6pt;letter-spacing:.16em;color:#a08db6;margin:.5mm 0 1mm}
.gyro-cards p{margin:0;font-size:7pt;color:#4b3d5c}
.gyro-table{width:100%;border-collapse:collapse;font-size:7.2pt;margin-top:3.5mm}
.gyro-table th{background:#f1e9f9;color:var(--purple);text-align:left;padding:1.5mm 2.4mm;
  border-bottom:.3mm solid #e0d3ee;font-weight:700}
.gyro-table td{padding:1.4mm 2.4mm;border-bottom:.2mm solid #eee7f5;color:#4b3d5c}
.gyro-table td:first-child{font-weight:700;color:#231531;width:24mm}

@media print{
  body{background:#fff}
  .page{margin:0;box-shadow:none}
  .panel{box-shadow:none}
}
@page{size:A4;margin:0}
'''


def main():
    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>《街头霸王6》全角色出招表 · 可打印版</title>
<style>{CSS}</style>
</head>
<body>
{render()}
</body>
</html>'''
    out = os.path.join(HERE, "sf6-movelist.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("pages:", TOTAL_PAGES, "content pages:", len(pages))
    print("char starts:", char_pages)
    print("wrote", out, len(html))


if __name__ == "__main__":
    main()
