# -*- coding: utf-8 -*-
"""tests/test_private_before_reply_only_ego.py —— 私聊 before_reply 只派 ego（2026-12-15）

背景：私聊主链 _run_ego_before_reply 只收 plugin_name=="ego" 的注入，但
pm.execute_hooks("before_reply") 会把所有旧式插件都跑一遍：
web_search / bili 会真去拉网，结果却被丢掉。

判据：
  [A] PluginManager.execute_hooks(only={"ego"}) 只调用 ego
  [B] 不带 only 时行为不变（群聊路径）
  [C] bot_core._run_ego_before_reply 走 only={"ego"}：web_search/bili 不执行，
      ego 注入照常回收
  [D] 源码接线：私聊调用点带 only={"ego"}；群聊两处没有 only
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import bot_core as bc  # noqa: E402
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


def mk_pm(calls):
    pm = PluginManager.__new__(PluginManager)
    pm._plugins = {}
    pm._hook_stats = {}

    def legacy(name, fn, pri=10):
        pm._plugins[name] = {
            "tier": "legacy", "module": None,
            "meta": {"name": name, "enabled": True, "priority": pri},
            "hooks": {"before_reply": fn},
        }

    def ego(**kw):
        calls.append("ego")
        return {"action": "inject", "content": "EGO-CTX", "temperature": 0.7}

    def ws(**kw):
        calls.append("web_search")
        return {"action": "inject", "content": "WS-CTX"}

    def bili(**kw):
        calls.append("bili")
        return {"action": "inject", "content": "BILI-CTX"}

    legacy("ego", ego, 20)
    legacy("web_search", ws, 40)
    legacy("bili", bili, 45)
    return pm


def main():
    print("=== A) only={'ego'} 只调 ego ===")
    calls = []
    pm = mk_pm(calls)
    r = pm.execute_hooks("before_reply", only={"ego"},
                         message="hi", group_id="", context={})
    check("A1 只有 ego 被调", calls == ["ego"], calls)
    check("A2 结果只有 ego", [n for n, _ in r] == ["ego"], r)

    print("\n=== B) 不带 only 不变 ===")
    calls2 = []
    pm2 = mk_pm(calls2)
    r2 = pm2.execute_hooks("before_reply", message="hi", group_id="20001", context={})
    check("B1 三个都调（群聊行为）", set(calls2) == {"ego", "web_search", "bili"}, calls2)
    check("B2 结果三个都在", len(r2) == 3, r2)

    print("\n=== C) _run_ego_before_reply 走 only ===")
    calls3 = []
    pm3 = mk_pm(calls3)
    o_ok = bc.PLUGIN_OK
    o_get = bc.get_plugin_manager
    o_plan = getattr(bc, "_plan_plugin_inject", None)
    bc.PLUGIN_OK = True
    bc.get_plugin_manager = lambda: pm3
    bc._plan_plugin_inject = lambda parts, tag="": ("|".join(p[2] for p in parts), parts)
    try:
        txt, temp = bc._run_ego_before_reply("在吗", group_id="", ctx={"scope": "private"})
    finally:
        bc.PLUGIN_OK = o_ok
        bc.get_plugin_manager = o_get
        if o_plan is not None:
            bc._plan_plugin_inject = o_plan
    check("C1 web_search/bili 没被调用", calls3 == ["ego"], calls3)
    check("C2 ego 注入被回收", "EGO-CTX" in (txt or ""), txt)
    check("C3 温度带回来了", temp == 0.7, temp)

    print("\n=== D) 源码接线 ===")
    src = open(os.path.join(ROOT, "bot_core.py"), encoding="utf-8").read()
    i = src.find('def _run_ego_before_reply')
    i2 = src.find('def ', i + 10)
    seg = src[i:i2] if i2 > 0 else src[i:i + 3000]
    check("D1 私聊只在 ego 路径：only={\"ego\"}", 'only={"ego"}' in seg, seg[:80])
    check("D2 其它两处群聊 execute_hooks 没带 only",
          src.count('pm.execute_hooks("before_reply", message=merged_text') >= 1)

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
