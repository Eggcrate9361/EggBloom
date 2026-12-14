# -*- coding: utf-8 -*-
"""tests/test_plugin_hook_timing.py —— 钩子耗时记账（2026-12-14，先记不裁）

背景：钩子是同步调用，一个慢插件能拖住整轮回复，而现在的日志里看不出是谁慢。
这一版只记账、不中断，为将来加超时/降级攒分布数据。

判据：
  [A] 四条派发路径都记账：旧式 execute_hooks、链式 execute_hook_chain、
      类型化 execute_typed_hooks / _first
  [B] 统计字段齐全（count / total / max / last / slow），且是副本不是内部引用
  [C] 慢调用打一行日志，但不中断、不改返回值
  [D] 抛异常的插件照样记账，且不影响其它插件（原有隔离契约不变）
  [E] dump_hook_stats 能落盘
"""
import io
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from plugins.plugin_manager import PluginManager  # noqa: E402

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


def mk_legacy(name, priority, fn, hook="before_reply"):
    return (name, {
        "tier": "legacy", "module": None,
        "meta": {"name": name, "enabled": True, "priority": priority},
        "hooks": {hook: fn},
    })


def mk_spec(name, priority, fn, hook="on_message"):
    return (name, {
        "tier": "spec", "module": None, "ctx": object(),
        "meta": {"name": name, "enabled": True, "priority": priority},
        "hooks": {hook: fn},
    })


def new_pm(*plugins):
    pm = PluginManager.__new__(PluginManager)
    pm._plugins = dict(plugins)
    pm._hook_stats = {}
    return pm


def main():
    print("=== A) 四条路径都记账 ===")
    pm = new_pm(mk_legacy("legacy_a", 10, lambda **kw: None))
    pm.execute_hooks("before_reply")
    check("A1 旧式 execute_hooks", "legacy_a|before_reply" in pm.hook_stats(),
          pm.hook_stats())

    pm = new_pm(mk_legacy("chain_a", 10,
                          lambda **kw: {"action": "override", "reply": "改过"},
                          hook="after_reply"))
    pm.execute_hook_chain("after_reply", text_key="reply", reply="原文")
    check("A2 链式 execute_hook_chain", "chain_a|after_reply" in pm.hook_stats(),
          pm.hook_stats())

    pm = new_pm(mk_spec("spec_a", 10, lambda ctx, **kw: "pong"))
    pm.execute_typed_hooks("on_message", event={})
    check("A3 类型化 execute_typed_hooks", "spec_a|on_message" in pm.hook_stats(),
          pm.hook_stats())

    pm = new_pm(mk_spec("spec_b", 10, lambda ctx, **kw: "pong"))
    pm.execute_typed_hooks_first("on_message", event={})
    check("A4 类型化 _first", "spec_b|on_message" in pm.hook_stats(), pm.hook_stats())

    print("\n=== B) 字段与副本 ===")
    pm = new_pm(mk_legacy("x", 10, lambda **kw: None))
    pm.execute_hooks("before_reply")
    st = pm.hook_stats()["x|before_reply"]
    check("B1 字段齐全",
          all(k in st for k in ("count", "total_ms", "max_ms", "last_ms", "slow")), st)
    check("B2 count=1", st["count"] == 1, st)
    snap = pm.hook_stats()
    snap["x|before_reply"]["count"] = 999
    check("B3 返回的是副本", pm.hook_stats()["x|before_reply"]["count"] == 1)

    print("\n=== C) 慢调用只记不裁 ===")
    def slow(**kw):
        time.sleep(0.05)
        return {"ok": True}
    pm = new_pm(mk_legacy("slowp", 10, slow))
    pm.SLOW_HOOK_MS = 10.0                      # 临时把阈值调到 10ms
    buf = io.StringIO()
    old, sys.stdout = sys.stdout, buf
    try:
        r = pm.execute_hooks("before_reply")
    finally:
        sys.stdout = old
    check("C1 打了慢日志", "耗时" in buf.getvalue() and "仅记录" in buf.getvalue(),
          buf.getvalue()[:120])
    check("C2 返回值没变", r and r[0][1] == {"ok": True}, r)
    check("C3 slow 计数 +1", pm.hook_stats()["slowp|before_reply"]["slow"] == 1)

    print("\n=== D) 异常照记且隔离 ===")
    def boom(**kw):
        raise RuntimeError("炸了")
    pm = new_pm(mk_legacy("bad", 5, boom),
                mk_legacy("good", 10, lambda **kw: {"ok": 1}))
    old, sys.stdout = sys.stdout, io.StringIO()
    try:
        r = pm.execute_hooks("before_reply")
    finally:
        sys.stdout = old
    check("D1 好的插件仍返回", any(n == "good" for n, _ in r), r)
    check("D2 炸的也记账", "bad|before_reply" in pm.hook_stats())

    print("\n=== E) 落盘 ===")
    pm = new_pm(mk_legacy("dump", 10, lambda **kw: None))
    pm.execute_hooks("before_reply")
    path = os.path.join(tempfile.mkdtemp(prefix="hookstats_"), "s.json")
    ok = pm.dump_hook_stats(path)
    data = json.load(open(path, encoding="utf-8")) if ok else {}
    check("E1 dump 成功", ok and "dump|before_reply" in data, data)

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
