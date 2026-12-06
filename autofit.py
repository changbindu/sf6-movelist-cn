#!/usr/bin/env python3
"""用 headless Chrome 实测每页内容高度，自动调整 --fs 填满页面（不溢出）。"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, "sf6-movelist-1p.html")
TMP = "/tmp/opencode/fit.html"
DUMP = "/tmp/opencode/fit_dump.html"

SCRIPT = r"""
<script>
window.addEventListener('load', function(){
  var out=[];
  document.querySelectorAll('.cpage').forEach(function(p){
    var cols=p.querySelector('.cols');
    var top=cols.getBoundingClientRect().top;
    var used=0;
    p.querySelectorAll('.col').forEach(function(c){
      var kids=c.children;
      if(kids.length){
        var b=kids[kids.length-1].getBoundingClientRect().bottom-top;
        if(b>used) used=b;
      }
    });
    var fs=parseFloat(getComputedStyle(cols).fontSize);
    out.push({idx:p.getAttribute('data-idx'), fs:fs, used:used, avail:cols.clientHeight});
  });
  var pre=document.createElement('pre');
  pre.id='MEASURE';
  pre.style.display='none';
  pre.textContent=JSON.stringify(out);
  document.body.appendChild(pre);
});
</script>
"""


def measure(html):
    with open(TMP, "w", encoding="utf-8") as f:
        f.write(html.replace("</body>", SCRIPT + "</body>"))
    subprocess.run(
        ["google-chrome", "--headless=new", "--disable-gpu", "--no-sandbox",
         "--allow-file-access-from-files", "--virtual-time-budget=4000",
         "--dump-dom", "file://" + TMP],
        stdout=open(DUMP, "w", encoding="utf-8"), stderr=subprocess.DEVNULL, timeout=120,
    )
    txt = open(DUMP, encoding="utf-8", errors="ignore").read()
    m = re.search(r'<pre id="MEASURE"[^>]*>(.*?)</pre>', txt, re.S)
    if not m:
        raise SystemExit("measure not found")
    return json.loads(m.group(1))


def apply(html, results):
    for r in results:
        idx = r["idx"]
        fs, used, avail = r["fs"] * 0.75, max(1, r["used"]), max(1, r["avail"])
        if used < avail * 0.995:
            new = min(9.6, fs * avail / used * 0.985)
        else:
            new = max(5.7, fs * avail / used * 0.99)
        # 只在该页的内联样式里替换
        pat = re.compile(r'(data-idx="' + re.escape(idx) + r'"[^>]*--fs:)([\d.]+)(pt)')
        html = pat.sub(lambda m: f"{m.group(1)}{new:.2f}{m.group(3)}", html, count=1)
    return html


GUIDE_SCRIPT = r"""
<script>
window.addEventListener('load', function(){
  var out=[];
  document.querySelectorAll('.page').forEach(function(p){
    var wrap=p.querySelector('.gwrap');
    if(!wrap) return;
    var pr=p.getBoundingClientRect();
    var wr=wrap.getBoundingClientRect();
    var foot=p.querySelector('.runfoot');
    var pb=parseFloat(getComputedStyle(p).paddingBottom);
    // 可用高度 = 页脚上沿 - 正文起点（不能用整页高度，否则会漏算页眉）
    var limit=foot? foot.getBoundingClientRect().top - 4 : pr.bottom - pb;
    var avail=limit - wr.top;
    var z=parseFloat(getComputedStyle(wrap).zoom)||1;
    out.push({used:Math.round(wr.height*100)/100, avail:Math.round(avail*100)/100, z:z});
  });
  var pre=document.createElement('pre');pre.id='MEASURE';pre.style.display='none';
  pre.textContent=JSON.stringify(out);document.body.appendChild(pre);
});
</script>
"""


def guide_fit(path):
    html = open(path, encoding="utf-8").read()
    if "--gz:" not in html:
        return
    z = 1.0
    for it in range(4):
        # 把当前 --gz 写进 html 再测
        html = re.sub(r"--gz:[0-9.]+", f"--gz:{z:.3f}", html)
        res = measure_with(html, GUIDE_SCRIPT)
        if not res:
            print("guide: no wrap found in", path)
            return
        r = res[0]
        used, avail = r["used"], r["avail"]
        slack = round((avail - used) / avail * 100, 1)
        print(f"guide {path.split('/')[-1]} iter {it} z={z:.3f} used={used:.0f} avail={avail:.0f} slack={slack}%")
        if used <= avail - 1:
            break
        z = max(0.6, min(1.0, z * avail / used * 0.995))
    open(path, "w", encoding="utf-8").write(html)
    print("guide updated", path, "z=", f"{z:.3f}")


def measure_with(html, script):
    with open(TMP, "w", encoding="utf-8") as f:
        f.write(html.replace("</body>", script + "</body>"))
    subprocess.run(
        ["google-chrome", "--headless=new", "--disable-gpu", "--no-sandbox",
         "--allow-file-access-from-files", "--virtual-time-budget=4000",
         "--dump-dom", "file://" + TMP],
        stdout=open(DUMP, "w", encoding="utf-8"), stderr=subprocess.DEVNULL, timeout=120,
    )
    txt = open(DUMP, encoding="utf-8", errors="ignore").read()
    m = re.search(r'<pre id="MEASURE"[^>]*>(.*?)</pre>', txt, re.S)
    if not m:
        raise SystemExit("measure not found")
    return json.loads(m.group(1))


def main():
    html = open(HTML, encoding="utf-8").read()
    for it in range(3):
        res = measure(html)
        slack = []
        for r in res:
            slack.append(round((r["avail"] - r["used"]) / r["avail"] * 100, 1))
        print("iter", it, "slack%", min(slack), max(slack))
        html = apply(html, res)
    open(HTML, "w", encoding="utf-8").write(html)
    print("updated", HTML)
    # 攻略页自动缩放：两个版本分别适配
    guide_fit(HTML)
    guide_fit(os.path.join(HERE, "sf6-movelist.html"))


if __name__ == "__main__":
    main()
