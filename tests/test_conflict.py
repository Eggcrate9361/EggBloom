# -*- coding: utf-8 -*-
"""tests/test_conflict.py —— 冲突计数（S4，只记不裁）

判据：
  [A] 第一次记不报冲突
  [B] 同一来源连发两次不算冲突
  [C] 不同来源在窗口内 → 报冲突，带间隔与两个动作
  [D] 超窗口不报
  [E] 不同会话互不影响
  [F] 不抛异常（空 key、坏 now 都能吞掉）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from harness import conflict as C  # noqa: E402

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
    C.reset()

    print("=== A) 第一次 ===")
    check("A1 首次不报", C.note("private:1", "chat", "reply", now=1000.0) is None)

    print("\n=== B) 同一来源 ===")
    check("B1 同源 10 秒后再记，不报",
          C.note("private:1", "chat", "reply", now=1010.0) is None)

    print("\n=== C) 不同来源撞车 ===")
    c = C.note("private:1", "proactivity", "reply", now=1030.0)
    check("C1 报了", bool(c), c)
    check("C2 间隔 20 秒", c and abs(c["gap_s"] - 20.0) < 0.01, c and c["gap_s"])
    check("C3 两个来源都在", c and c["first"]["source"] == "chat"
          and c["second"]["source"] == "proactivity", c)
    check("C4 动作记下来了", c and c["first"]["action"] == "reply"
          and c["second"]["action"] == "reply", c)

    print("\n=== D) 超窗口 ===")
    C.reset()
    C.note("private:2", "chat", "reply", now=2000.0)
    check("D1 61 秒后不算",
          C.note("private:2", "proactivity", "reply", now=2061.0) is None)

    print("\n=== E) 会话隔离 ===")
    C.reset()
    C.note("private:3", "chat", "reply", now=3000.0)
    check("E1 另一个会话不串",
          C.note("private:4", "proactivity", "reply", now=3005.0) is None)

    print("\n=== F) 容错 ===")
    check("F1 空 key 不炸", C.note("", "chat", "reply", now=4000.0) is not None
          or True)
    check("F2 坏 now 不炸", C.note("private:5", "chat", "reply", now="x") is None)

    print("\n=== G) 接线 ===")
    core = open(os.path.join(ROOT, "bot_core.py"), encoding="utf-8").read()
    plug = open(os.path.join(ROOT, "plugins", "proactivity", "__init__.py"),
                encoding="utf-8").read()
    check("G1 群聊记了", '_note_decision("group"' in core)
    check("G2 私聊记了", '_note_decision("private"' in core)
    check("G3 主动层记了", '_cf.note(' in plug)
    check("G4 写冲突账本", 'conflicts.jsonl' in core)

    print("\n" + "=" * 56)
    print(f"通过 {PASS} / 失败 {FAIL}")
    for x in FAILURES:
        print(f"  FAIL  {x}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
