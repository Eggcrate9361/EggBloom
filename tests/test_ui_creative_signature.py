# -*- coding: utf-8 -*-
"""tests/test_ui_creative_signature.py —— P0 解构签名闸（2026-12-22）

「每页创意独立」不能只写在方案里：这里把已开工页的**签名标记**钉成契约。

  [A] 每个登记页的 <html data-plugin="…"> 与 <style id="pv-local"> 都在
  [B] 该页含登记的全部签名 class
  [C] 签名 class 彼此不串场（此页的签名词不得出现在别的页）
  [D] 任何页写了 data-plugin 就必须在本表登记（防止绕过方案随手开工）
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"

#: 已开工页 → 签名 token 列表（每页独占，不得在别页出现）
SIGNATURES = {
    "chat_style": ["cs-tape", "cs-feat", "cs-chip", "cs-deco", "cs-band"],
    "ego/chat_style": ["mrp-sheet", "mrp-ghost", "mrp-crop", "mrp-spine", "mrp-stamp", "mrp-block"],
    "qzone": ["qz-wall", "qz-polaroid", "qz-rail", "qz-ticket", "qz-tape", "qz-stamp-btn", "qz-hole"],
    "schedule": ["sch-strip", "sch-slot", "sch-stitch", "sch-receipt", "sch-weekwrap", "sch-note", "sch-ruler"],
    "vitals": ["vt-cards", "vt-card", "vt-lead", "vt-stamp", "vt-slip", "vt-colwrap", "vt-chartpaper"],
    "web_search": ["wse-stack", "wse-layer", "wse-l1", "wse-l2", "wse-l3", "wse-num", "wse-lever", "wse-sw", "wse-redact", "wse-deco"],
    "scheduler": ["tk-belt", "tk-ticket", "tk-stub", "tk-hole", "tk-ring", "tk-punch", "tk-blank", "tk-skel"],
    "group_chat_decider": ["gd-stack", "gd-sheet", "gd-quote", "gd-mark", "gd-bub", "gd-seal", "gd-exam", "gd-line"],
    "capabilities": ["pb-wrap", "pb-lane", "pb-rack", "pb-grid", "pb-jack", "pb-hole", "pb-cables", "pb-bus", "pb-paper", "pb-deco"],
    # 其余 P0 页随实现逐个登记：qzone / schedule / vitals /
    # web_search / scheduler / group_chat_decider / capabilities
}

PASS = 0
FAIL = 0
FAILURES = []


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [OK]   {name}")
    else:
        FAIL += 1
        FAILURES.append(name + (f"  → {extra}" if extra else ""))
        print(f"  [FAIL] {name}  {extra}")


def read_page(pid):
    p = PLUGINS / pid / "ui.html"
    if not p.exists():
        return None
    return p.read_text(encoding="utf-8", errors="replace")


def main():
    pages = {}
    for p in PLUGINS.rglob("ui.html"):
        if any(x in p.parts for x in ("__pycache__", "_ui", "data", "legacy")):
            continue
        pid = str(p.parent.relative_to(PLUGINS)).replace("\\", "/")
        pages[pid] = p.read_text(encoding="utf-8", errors="replace")

    print("=== A) 已登记页的骨架标记 ===")
    for pid, marks in SIGNATURES.items():
        html = pages.get(pid)
        check(f"A {pid} 页面存在", html is not None)
        if not html:
            continue
        check(f"A {pid} data-plugin 对得上", f'data-plugin="{pid}"' in html)
        check(f"A {pid} 有 pv-local 局部样式块", '<style id="pv-local">' in html)

    print("\n=== B) 签名 class 都在本页 ===")
    for pid, marks in SIGNATURES.items():
        html = pages.get(pid) or ""
        for mk in marks:
            check(f"B {pid} 含 {mk}", mk in html)

    print("\n=== C) 签名互不串场 ===")
    for pid, marks in SIGNATURES.items():
        for other, html in pages.items():
            if other == pid:
                continue
            hits = [mk for mk in marks if mk in html]
            check(f"C {pid} 的签名不在 {other}", not hits, hits[:3])

    print("\n=== D) 有 data-plugin 的页必须登记 ===")
    unregistered = sorted(pid for pid, html in pages.items()
                          if "data-plugin=" in html and pid not in SIGNATURES)
    check("没有未登记的 data-plugin 页", not unregistered, unregistered[:5])

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
