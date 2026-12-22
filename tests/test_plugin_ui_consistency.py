# -*- coding: utf-8 -*-
"""tests/test_plugin_ui_consistency.py —— 插件 UI 一致性闸（2026-12-18）

把「所有插件页面长得像一套」变成可回归的静态契约（不用 Playwright）：

  [A] 每个 plugins/**/ui.html 都有 charset / viewport / 非空 title
  [B] 每个页面的 <style id="pv-kit"> 与 plugins/_ui/kit.css 同源（逐字一致）——
      防止有的页用旧版 kit、有的用新版（历史上 v2 快照存过三份：标准 / 旧版 / 占位符）
  [C] kit.css 覆盖共用层样式（.eb-select / .eb-toast / .eb-modal）
  [D] 页面里不得再有裸 alert(（统一走 EBUI.toast；没有 EBUI 时退 console）
  [E] 页面里不得再有裸 confirm(（2026-12-18 起统一走 EBUI.confirm；只剩 ebConfirm
      辅助函数里的 window.confirm 退化分支）
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = (ROOT / "plugins" / "_ui" / "kit.css").read_text(encoding="utf-8").strip("\n")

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


def pages():
    out = []
    for p in sorted((ROOT / "plugins").rglob("ui.html")):
        parts = p.relative_to(ROOT).parts
        if any(x in parts for x in ("__pycache__", "_ui", "data", "legacy")):
            continue
        out.append(p)
    return out


def main():
    ps = pages()
    check("找到插件页（≥20）", len(ps) >= 20, len(ps))

    a_bad, b_bad, d_bad, c_bad, confirm_helpers = [], [], [], [], []
    for p in ps:
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        s = p.read_text(encoding="utf-8", errors="replace")
        low = s.lower()
        if ('charset="utf-8"' not in low or 'name="viewport"' not in low
                or not re.search(r"<title>\s*[^<\s][^<]*</title>", s)):
            a_bad.append(rel)
        m = re.search(r'<style[^>]*id="pv-kit"[^>]*>(.*?)</style>', s, re.S)
        body = (m.group(1) if m else "")
        # 内联块首行是标记 /*PV-KIT*/（inject_ui_kit.py 的幂等标记），比内容时去掉
        if body.lstrip("\n").startswith("/*PV-KIT*/"):
            body = body.lstrip("\n")[len("/*PV-KIT*/"):]
        body = body.strip("\n")
        if body != KIT:
            b_bad.append(rel)
        if re.search(r"(?<!EBUI\.)(?<![.\w])alert\(", s):
            d_bad.append(rel)
        if re.search(r"(?<![.\w])confirm\(", s):
            c_bad.append(rel)
        if "function ebConfirm(" in s:
            confirm_helpers.append(rel)

    print("=== A) 每页 charset / viewport / title ===")
    check("全部齐全", not a_bad, a_bad[:5])
    print("\n=== B) pv-kit 与 kit.css 同源 ===")
    check("全部逐字一致", not b_bad, b_bad[:5])
    print("\n=== C) kit.css 含共用层样式 ===")
    for cls in (".eb-select", ".eb-toast", ".eb-modal"):
        check(f"kit.css 有 {cls}", cls in KIT)
    print("\n=== D) 页面无裸 alert( ===")
    check("全部清零", not d_bad, d_bad[:5])
    print("\n=== E) 页面无裸 confirm( ===")
    check("全部清零（window.confirm 仅允许出现在 ebConfirm 退化分支）", not c_bad, c_bad[:5])
    print("  已带 ebConfirm 辅助的页数: %d" % len(confirm_helpers))

    print("\n=== F) 共享反馈层（plugin-ui.js）===")
    kit_js = (ROOT / "webui" / "plugin-ui.js").read_text(encoding="utf-8")
    check("F1 fetch 失败兜底（包了 window.fetch）", "_origFetch" in kit_js and "window.fetch =" in kit_js)
    check("F2 未捕获 Promise 拒绝 → toast", "unhandledrejection" in kit_js)
    check("F3 脚本错误 → toast", "'error'" in kit_js and "页面脚本出错" in kit_js)
    check("F4 .pv-msg 自动补 aria-live", "enhanceMsgStates" in kit_js and "aria-live" in kit_js)

    print("\n=== G) 反馈薄弱页已补（样板/补丁）===")
    cap = (ROOT / "plugins" / "capabilities" / "ui.html").read_text(encoding="utf-8")
    check("G1 capabilities 有 #msg + notify + EBUI.toast",
          'id="msg"' in cap and "function notify(" in cap and "EBUI.toast" in cap)
    dec = (ROOT / "plugins" / "group_chat_decider" / "ui.html").read_text(encoding="utf-8")
    check("G2 decider 的 setMsg 同时弹 toast（uiToast→EBUI.toast 双通道）",
          "uiToast(" in dec and "EBUI.toast" in dec and "setMsg" in dec)

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
