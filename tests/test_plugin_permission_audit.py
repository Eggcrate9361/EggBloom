# -*- coding: utf-8 -*-
"""tests/test_plugin_permission_audit.py —— 权限调用期审计（2026-12-15，先只 audit）

口径：
  [A] 清单没声明就记一笔（key=插件|能力|权限），首次打一行告警；调用照常放行、返回值不变；
      同一组合后续只计数不再刷日志。
  [B] 声明了就不记；无清单的老插件豁免；测试替身缺审计方法也不影响调用。
  [C] 覆盖 http_get/http_post/ai_chat/send_text/send_image/send_video/api_call；
      send_group/send_private 走 send_text，不重复记。
  [D] permission_audit() 返回副本；dump 能落盘。
"""
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from plugins import abi as A  # noqa: E402
from plugins.abi import PluginContext  # noqa: E402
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


def mk_pm(manifests):
    pm = PluginManager.__new__(PluginManager)
    pm._manifests = manifests
    pm._perm_audit = {}
    pm._perm_audit_logged = set()
    pm._host_api = {
        "send_text": lambda text, target=None, group_id=None: True,
        "send_image": lambda p, target=None, group_id=None: True,
        "send_video": lambda p, target=None, group_id=None, thumb="": True,
        "api_call": lambda action, params=None: {"ok": 1},
    }
    return pm


def capture(fn):
    buf = io.StringIO()
    old, sys.stdout = sys.stdout, buf
    try:
        r = fn()
    finally:
        sys.stdout = old
    return r, buf.getvalue()


def main():
    print("=== A) 缺声明：记账 + 告警 + 放行 ===")
    pm = mk_pm({"bare": {"id": "bare", "permissions": []}})
    ctx = PluginContext("bare", manager=pm)
    r, out = capture(lambda: ctx.send_text("hi"))
    check("A1 返回 True（没拦）", r is True, r)
    check("A2 记了一笔", pm.permission_audit().get("bare|send_text|send") == 1,
          pm.permission_audit())
    check("A3 告警一行且写明未拦截", "权限审计" in out and "未拦截" in out, out[:120])
    r2, out2 = capture(lambda: ctx.send_text("hi again"))
    check("A4 第二次只计数不刷日志",
          r2 is True and pm.permission_audit()["bare|send_text|send"] == 2 and out2 == "",
          (r2, out2))

    print("\n=== B) 声明了不记 / 无清单豁免 / 替身缺方法 ===")
    pm2 = mk_pm({"net": {"id": "net", "permissions": ["network"]}})
    ctx2 = PluginContext("net", manager=pm2)
    old_http = A._http
    A._http = lambda *a, **k: {"ok": 1}
    try:
        r3 = ctx2.http_get("http://example.com")
    finally:
        A._http = old_http
    check("B1 声明 network → http_get 不记", r3 == {"ok": 1} and pm2.permission_audit() == {},
          pm2.permission_audit())
    pm3 = mk_pm({})
    ctx3 = PluginContext("nomanifest", manager=pm3)
    r4, out4 = capture(lambda: ctx3.send_text("hi"))
    check("B2 无清单豁免", r4 is True and pm3.permission_audit() == {} and out4 == "")
    fake_mgr = type("M", (), {"_host_api": {"send_text": lambda t, **k: True}})()
    ctx4 = PluginContext("x", manager=fake_mgr)
    try:
        r5 = ctx4.send_text("hi")
        ok5 = r5 is True
    except Exception as e:
        ok5 = False
    check("B3 替身缺审计方法不影响调用", ok5)

    print("\n=== C) 覆盖各能力；send_group 不重复记 ===")
    pm = mk_pm({"bare": {"id": "bare", "permissions": []}})
    ctx = PluginContext("bare", manager=pm)
    A._http = lambda *a, **k: {"ok": 1}
    try:
        ctx.http_get("u"); ctx.http_post("u", {"a": 1})
        ctx.send_image("p"); ctx.send_video("p"); ctx.api_call("get_self_info")
        ctx.send_group("123", "hi"); ctx.send_private("456", "hi")
    finally:
        A._http = old_http
    au = pm.permission_audit()
    check("C1 network 两条", au.get("bare|http_get|network") == 1
          and au.get("bare|http_post|network") == 1, au)
    check("C2 send_image/send_video/api_call 都记",
          all(k in au for k in ("bare|send_image|send", "bare|send_video|send",
                                "bare|api_call|send")), au)
    check("C3 send_group/send_private 只记在 send_text 上（合计 2）",
          au.get("bare|send_text|send") == 2 and not any("send_group" in k or "send_private" in k
                                                         for k in au), au)

    pm = mk_pm({"bare": {"id": "bare", "permissions": []}})
    ctx = PluginContext("bare", manager=pm)
    pm._ai_client = type("C", (), {"call": lambda self, *a, **k: ("好", [], {})})()
    r6 = ctx.ai_chat([{"role": "user", "content": "hi"}])
    check("C4 ai_chat 记 ai 且返回正文", r6 == "好"
          and pm.permission_audit().get("bare|ai_chat_raw|ai") == 1, pm.permission_audit())

    print("\n=== D) 副本与落盘 ===")
    snap = pm.permission_audit()
    snap["bare|ai_chat_raw|ai"] = 999
    check("D1 返回副本", pm.permission_audit()["bare|ai_chat_raw|ai"] == 1)
    path = os.path.join(tempfile.mkdtemp(prefix="permaudit_"), "a.json")
    ok = pm.dump_permission_audit(path)
    data = json.load(open(path, encoding="utf-8")) if ok else {}
    check("D2 落盘成功", ok and data.get("bare|ai_chat_raw|ai") == 1, data)

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
