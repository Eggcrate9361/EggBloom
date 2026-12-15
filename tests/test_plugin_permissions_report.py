# -*- coding: utf-8 -*-
"""tests/test_plugin_permissions_report.py —— 权限声明对照工具自检（2026-12-15）

只验静态扫描器本身：映射表、真实清单里的已知差异、无清单豁免、
以及"工具不改文件"（只读）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import plugin_permissions_report as R  # noqa: E402

PASS, FAIL = 0, 0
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


def main():
    print("=== A) 映射表 ===")
    check("A1 http_get → network", R.API_PERMISSION["http_get"] == "network")
    check("A2 send_text → send", R.API_PERMISSION["send_text"] == "send")
    check("A3 ai_chat → ai", R.API_PERMISSION["ai_chat"] == "ai")
    check("A4 api_call → send", R.API_PERMISSION["api_call"] == "send")

    rows = {r["plugin"]: r for r in R.build_report()}

    print("\n=== B) 真实清单 ===")
    check("B1 至少 20 份清单", len([r for r in rows.values() if r["has_manifest"]]) >= 20,
          len(rows))
    pro = rows.get("proactivity") or {}
    check("B2 proactivity 声明 read/ai/send（已补齐）",
          all(x in (pro.get("declared") or []) for x in ("read", "ai", "send"))
          and not (pro.get("missing") or []),
          (pro.get("declared"), pro.get("missing")))
    ws = rows.get("web_search") or {}
    check("B3 web_search 声明 network、无缺声明",
          "network" in (ws.get("declared") or []) and not (ws.get("missing") or []),
          ws)

    print("\n=== C) 无清单豁免 ===")
    legacy = [r for r in rows.values() if not r["has_manifest"]]
    flagged = [r["plugin"] for r in rows.values() if r["missing"]]
    check("B4 全仓清单当前 0 缺声明（护栏）", not flagged, flagged)
    check("C1 存在无清单目录且 declared 为 None",
          bool(legacy) and all(r["declared"] is None and r["missing"] == [] for r in legacy))

    print("\n=== D) 只读 ===")
    src = open(os.path.join(ROOT, "tools", "plugin_permissions_report.py"),
               encoding="utf-8").read()
    check("D1 工具里没有写/删调用",
          all(k not in src for k in (".write(", "os.remove", "shutil.rmtree")))

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
