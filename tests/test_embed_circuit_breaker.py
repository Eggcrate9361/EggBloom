# -*- coding: utf-8 -*-
"""tests/test_embed_circuit_breaker.py —— embedding HTTP 兜底熔断（2026-12-18）

背景：本机 8083 没起 embedding 服务时，Windows 对 loopback 拒绝要 ~2s 才返回；
`recall_key_memories` 每条消息都 `_embedder.embed()` 一次，于是私聊每条消息
都白等 2s（真机日志：21s qq_agent 闸门 → 23s 记忆注入）。

判据：
  [A] 连接失败 → 第一次给出短超时（HTTP_TIMEOUT=0.5，不再 2s），之后熔断期内
      直接 None 且不再调 urlopen
  [B] 熔断到期后会再探一次
  [C] 成功返回向量：不熔断、recover _fail_count=0
  [D] 真实拒绝（未监听端口）第一次 ≤1.2s、第二次 <50ms
"""
import io
import json
import os
import sys
import time
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import plugins.ego.super_memory as sm  # noqa: E402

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
    print("=== A) 失败即熔断 ===")
    calls = {"n": 0}

    def boom(*a, **k):
        calls["n"] += 1
        raise urllib.error.URLError("refused")

    orig = sm.urllib.request.urlopen if hasattr(sm, "urllib") else None
    import urllib.request as ureq
    o_open = ureq.urlopen
    ureq.urlopen = boom
    try:
        e = sm._Embedder()
        e.DOWN_COOLDOWN = 300.0
        r1 = e.embed("今天在干嘛")
        r2 = e.embed("今天在干嘛")
        r3 = e.embed("别的事")
    finally:
        ureq.urlopen = o_open
    check("A1 第一次返回 None", r1 is None)
    check("A2 熔断期内不再调 urlopen（3 次只打 1 次）", calls["n"] == 1, calls)
    check("A3 熔断期后两次都 None", r2 is None and r3 is None)
    check("A4 超时常量是 0.5s", sm._Embedder.HTTP_TIMEOUT == 0.5, sm._Embedder.HTTP_TIMEOUT)

    print("\n=== B) 到期再探 ===")
    calls2 = {"n": 0}

    def boom2(*a, **k):
        calls2["n"] += 1
        raise urllib.error.URLError("still down")

    ureq.urlopen = boom2
    try:
        e2 = sm._Embedder()
        e2.embed("x")                       # 1 次，熔断
        e2._down_until = 0.0                # 模拟 300s 到期
        e2.embed("y")                       # 再探 1 次
    finally:
        ureq.urlopen = o_open
    check("B1 到期后再探一次", calls2["n"] == 2, calls2)

    print("\n=== C) 成功路径恢复 ===")

    class _Resp:
        def __init__(self, data):
            self._d = data
        def read(self):
            return self._d
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def ok(*a, **k):
        return _Resp(json.dumps({"data": [{"embedding": [0.1, 0.2, 0.3]}]}).encode())

    ureq.urlopen = ok
    try:
        e3 = sm._Embedder()
        e3._fail_count = 4
        v = e3.embed("好")
    finally:
        ureq.urlopen = o_open
    check("C1 成功返回向量", v == [0.1, 0.2, 0.3], v)
    check("C2 fail_count 归零、未熔断", e3._fail_count == 0 and e3._down_until == 0.0,
          (e3._fail_count, e3._down_until))

    print("\n=== D) 真实拒绝的耗时 ===")
    e4 = sm._Embedder(url="http://127.0.0.1:9/v1/embeddings")
    t0 = time.perf_counter()
    e4.embed("测一下")
    d1 = time.perf_counter() - t0
    t0 = time.perf_counter()
    e4.embed("测一下")
    d2 = time.perf_counter() - t0
    check("D1 第一次 ≤1.2s（原来 ~2s）", d1 <= 1.2, f"{d1*1000:.0f}ms")
    check("D2 第二次 <50ms（熔断）", d2 < 0.05, f"{d2*1000:.1f}ms")

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
