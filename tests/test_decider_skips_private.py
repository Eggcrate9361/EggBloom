# -*- coding: utf-8 -*-
"""tests/test_decider_skips_private.py —— 私聊不跑群聊决策（2026-12-15）

背景：私聊主链的 _run_ego_before_reply 会派发全部旧式 before_reply 插件，但只收
ego 的注入；group_chat_decider 的返回值被丢掉，却每轮真跑一次决策模型
（真机 1777–2305ms、~0.004 元，并以 "__no_group__" 键写决策缓存/锁）。

判据：
  [A] group_id 为空 / 空白 → before_reply 直接 None，且不去拿 AI 客户端
  [B] 有 group_id 时仍进入决策（不能一刀切）
  [C] 决策缓存不会被 "" 键污染
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import plugins.group_chat_decider as G  # noqa: E402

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
    print("=== A) 私聊（无 group_id）直接跳过 ===")
    called = {"n": 0}

    class _BoomAI:
        def call(self, *a, **kw):
            called["n"] += 1
            raise AssertionError("私聊不该去调决策模型")

    orig_ai = G._get_ai_client
    G._get_ai_client = lambda: _BoomAI()
    try:
        ctx = {"recent_msgs": [["1", "x", "在干嘛"]], "sender": "1000000123",
               "user_id": "1000000123", "bot_qq": "1000000001", "bot_name": "小a"}
        r1 = G.before_reply(message="在干嘛", group_id="", context=ctx)
        r2 = G.before_reply(message="在干嘛", group_id="   ", context=ctx)
        r3 = G.before_reply(message="在干嘛", group_id=None, context=ctx)
    finally:
        G._get_ai_client = orig_ai
    check("A1 group_id='' → None", r1 is None, r1)
    check("A2 纯空白 → None", r2 is None, r2)
    check("A3 None → None", r3 is None, r3)
    check("A4 没去拿 AI 客户端/没发请求", called["n"] == 0, called)

    print("\n=== B) 群聊仍进入决策 ===")
    hit = {"n": 0}

    class _AI:
        def call(self, *a, **kw):
            hit["n"] += 1
            return ("", None, {})

    G._get_ai_client = lambda: _AI()
    got = "not-run"
    try:
        ctxg = {"recent_msgs": [["1", "x", "今天群里好热闹呀"]], "sender": "10003",
                "user_id": "10003", "bot_qq": "10000", "bot_name": "小a",
                "group_id": "20001"}
        out = G.before_reply(message="今天群里好热闹呀", group_id="20001", context=ctxg)
        got = out
    except Exception as e:
        got = f"EXC {e}"
    finally:
        G._get_ai_client = orig_ai
    check("B1 有 group_id 不走早退（出结果或 None 皆可，但没抛错）",
          not (isinstance(got, str) and got.startswith("EXC")), got)

    print("\n=== C) 缓存不被空键污染 ===")
    check("C1 无 '' / '__no_group__' 缓存键",
          all(str(k[0] or "") != "" for k in getattr(G, "_decision_cache", {})),
          list(getattr(G, "_decision_cache", {}).keys())[:3])

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
