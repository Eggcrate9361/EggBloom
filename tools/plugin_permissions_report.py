# -*- coding: utf-8 -*-
"""tools/plugin_permissions_report.py —— 插件权限声明 vs 实际调用（只报告）

背景：`plugins/<id>/plugin.json` 有 `permissions` 字段（read/write/network/process…），
但目前只是声明——宿主 ABI 的能力调用（ctx.http_get / ctx.ai_chat / ctx.api_call …）
不看它。要给权限加闸门，先得知道"谁声明了什么、实际又用了什么"。

本工具只做**静态扫描**：
  1. 读每份 plugin.json 的 permissions（没有清单的老插件标为豁免）；
  2. 扫该插件 .py 里对宿主能力的调用；
  3. 把调用映射成所需权限，列出"声明了 / 缺声明"的差异。

不做任何拦截，不改任何文件。输出 markdown 表，可直接贴进报告。

用法：
    python tools/plugin_permissions_report.py            # 打印到 stdout
    python tools/plugin_permissions_report.py --json     # 机器可读
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

#: 宿主能力 → 所需权限。只列"明确需要"的；get_state/set_state 属于插件自己的状态，不列。
API_PERMISSION = {
    "http_get": "network", "http_post": "network",
    "ai_chat": "ai", "ai_chat_raw": "ai",
    "send_text": "send", "send_image": "send", "send_video": "send",
    "send_group": "send", "send_private": "send", "api_call": "send",
}

#: 只认 ctx 形态的调用（spec 插件拿到的 PluginContext；老插件常见 _ctx）
_CALL_RE = re.compile(r"\b(?:_?ctx)\.(%s)\s*\(" % "|".join(API_PERMISSION))


def _plugin_dirs():
    base = os.path.join(ROOT, "plugins")
    out = []
    for name in sorted(os.listdir(base)):
        d = os.path.join(base, name)
        if os.path.isdir(d) and not name.startswith("_") and name not in ("__pycache__",):
            out.append((name, d))
    return out


def scan_plugin(name, d):
    mf = os.path.join(d, "plugin.json")
    manifest = None
    if os.path.isfile(mf):
        try:
            manifest = json.load(open(mf, encoding="utf-8"))
        except Exception:
            manifest = {}
    declared = None if manifest is None else list(manifest.get("permissions") or [])

    used = {}
    for root, _dirs, files in os.walk(d):
        if "__pycache__" in root:
            continue
        for f in files:
            if not f.endswith(".py"):
                continue
            p = os.path.join(root, f)
            try:
                src = open(p, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            for m in _CALL_RE.finditer(src):
                api = m.group(1)
                used[api] = used.get(api, 0) + 1

    needed = sorted({API_PERMISSION[a] for a in used})
    missing = [] if declared is None else [p for p in needed if p not in declared]
    return {
        "plugin": name,
        "has_manifest": manifest is not None,
        "declared": declared,
        "used_apis": used,
        "needed": needed,
        "missing": missing,
    }


def build_report():
    rows = [scan_plugin(n, d) for n, d in _plugin_dirs()]
    return rows


def to_markdown(rows):
    lines = ["| 插件 | 清单 | 声明 | 实际用到 | 缺声明 |", "|---|---|---|---|---|"]
    for r in rows:
        if not r["has_manifest"]:
            lines.append("| %s | — | （无清单，豁免） | %s | — |" % (
                r["plugin"], ", ".join("%s×%d" % kv for kv in sorted(r["used_apis"].items())) or "—"))
            continue
        dec = ", ".join(r["declared"]) or "（空）"
        used = ", ".join("%s×%d" % kv for kv in sorted(r["used_apis"].items())) or "—"
        miss = ", ".join(r["missing"]) or "—"
        lines.append("| %s | ✓ | %s | %s | %s |" % (r["plugin"], dec, used, miss))
    return "\n".join(lines)


def main():
    rows = build_report()
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print(to_markdown(rows))
    with_mf = [r for r in rows if r["has_manifest"]]
    flagged = [r for r in with_mf if r["missing"]]
    print("\n清单 %d 份；有缺声明的 %d 份" % (len(with_mf), len(flagged)))
    if flagged:
        print("涉及权限：", ", ".join(sorted({p for r in flagged for p in r["missing"]})))
    return 0


if __name__ == "__main__":
    sys.exit(main())
