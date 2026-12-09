# -*- coding: utf-8 -*-
"""harness/conflict.py —— 同一会话里两次决策撞车（第 3 步 S4，先只记不裁）

## 为什么要先只记

主链（群聊/私聊回复）和主动层（proactivity、proactive_talk）是两条独立的路径。
理论上同一个会话可能在一分钟内被两边各说一句 —— 但到底有多常发生，没数据。

所以这一版**只计数、不裁决**：记下"谁先谁后、差多少秒"，不拦任何一条。
跑够样本再决定让谁让路（阈值、优先级都得从数据里来，不能拍脑袋）。

## 边界

- 同一个 source 连发两次不算冲突（那是同一条链自己的节奏）；
- 窗口默认 60 秒，可调；
- 进程内内存表，重启即清空，不落盘、不参与任何判断；
- 永不抛异常：记账坏了也不能影响发送。
"""
from __future__ import annotations

import threading
import time

#: 两次决策相隔多少秒内算"撞车"
WINDOW_S = 60.0

_lock = threading.Lock()
_last: dict = {}


def note(key: str, source: str, action: str, now: float | None = None) -> dict | None:
    """记一次决策。同一 key 在窗口内被**不同来源**又记一次 → 返回冲突描述。

    key     —— 会话标识，建议 "scene:target"
    source  —— 谁做的决定：chat / proactivity / proactive_talk …
    action  —— 统一动作名（Action 的字符串值）
    """
    try:
        k = str(key or "")
        src = str(source or "?")
        ts = float(now if now is not None else time.time())
        with _lock:
            prev = _last.get(k)
            _last[k] = {"ts": ts, "source": src, "action": str(action or "")}
        if not prev:
            return None
        gap = ts - float(prev.get("ts") or 0.0)
        if gap < 0 or gap >= WINDOW_S:
            return None
        if str(prev.get("source")) == src:
            return None
        return {
            "key": k,
            "gap_s": round(gap, 1),
            "window_s": WINDOW_S,
            "first": {"source": prev.get("source"), "action": prev.get("action")},
            "second": {"source": src, "action": str(action or "")},
        }
    except Exception:
        return None


def reset() -> None:
    """清空内存表（用例与重启用）。"""
    with _lock:
        _last.clear()


def snapshot() -> dict:
    """当前见过的会话与最近一次决策（只读副本，排障用）。"""
    with _lock:
        return {k: dict(v) for k, v in _last.items()}
