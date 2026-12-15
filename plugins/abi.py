# -*- coding: utf-8 -*-
"""EggBloom 插件 ABI v1 —— 面向第三方插件的稳定契约。

真正的插件三原则：
1. 不 import 主程序（禁止 `import __main__` / `import bot_core` / 直读 bot_config.json）；
2. 只通过 `ctx`（PluginContext）访问能力（配置、日志、状态、AI、HTTP）；
3. 声明式 `PLUGIN_MANIFEST` + 显式 `PLUGIN_HOOKS`，由管理器做版本/依赖校验。

第三方插件写法（最小示例）：

    from plugins.abi import PluginContext

    PLUGIN_SPEC = 1
    PLUGIN_MANIFEST = {
        "name": "my_plugin",
        "version": "1.0.0",
        "api_version": 1,          # 必须 <= abi.PLUGIN_API_VERSION
        "author": "you",
        "description": "...",
        "dependencies": [],        # 预留：其他插件名
        "priority": 50,            # hook 派发优先级（升序）
        "default_enabled": False,
    }

    def on_message(ctx: PluginContext, event: dict):
        # event: {"type": "group"|"private", "group_id", "sender", "text", "message_id", "time"}
        if (event.get("text") or "").strip() == "!ping":
            return "pong"
        return None   # 不干预

    PLUGIN_HOOKS = {"on_load": on_load, "on_message": on_message}

说明：
- 现有内置插件（PLUGIN_META 老式）不受影响，走旧通道；
- 新插件统一用 PLUGIN_SPEC=1 的 ABI，管理器只对 spec 插件做版本校验与门面注入；
- on_message 返回非空字符串 = 插件回复，由主程序发送并跳过 AI。
"""
from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, List, Optional

PLUGIN_API_VERSION = 2

# ── 钩子名（签名见各自文档） ──
HOOK_LOAD = "on_load"                    # (ctx)
HOOK_ENABLE = "on_enable"                # (ctx)
HOOK_DISABLE = "on_disable"              # (ctx)
HOOK_UNLOAD = "on_unload"                # (ctx)
HOOK_MESSAGE = "on_message"              # (ctx, event) -> Optional[str]
HOOK_BEFORE_REPLY = "on_before_reply"    # (ctx, event) -> Optional[dict]
HOOK_AFTER_REPLY = "on_after_reply"      # (ctx, event, reply) -> Optional[str]
HOOK_EVENT = "on_event"                  # (ctx, event_name, payload) -> None

# ── 权限审计（2026-12-15，先只 audit 不拦）───────────────────────
#: 宿主能力 → plugin.json 里应声明的权限名。
#: 与 tools/plugin_permissions_report.py 的静态映射保持同一张表：
#:   网络能力 → network；共享模型 → ai；发消息/调 OneBot → send。
_PERMISSION_FOR_API = {
    "http_get": "network", "http_post": "network",
    "ai_chat_raw": "ai", "ai_chat": "ai",
    "send_text": "send", "send_image": "send", "send_video": "send",
    "api_call": "send",
}


def validate_manifest(manifest: Dict[str, Any]) -> Optional[str]:
    """校验 manifest，返回错误信息或 None。"""
    if not isinstance(manifest, dict):
        return "PLUGIN_MANIFEST 必须是 dict"
    name = manifest.get("name")
    if not name or not str(name).strip():
        return "manifest 缺少 name（插件名，字母数字下划线）"
    try:
        api_version = int(manifest.get("api_version") or 1)
    except (TypeError, ValueError):
        return "api_version 必须是整数"
    if api_version > PLUGIN_API_VERSION:
        return f"api_version {api_version} 超出当前支持的 {PLUGIN_API_VERSION}"
    return None


class PluginContext:
    """插件门面：所有能力都从这里拿，不接触主程序全局状态。"""

    def __init__(self, name: str, version: str = "0.0.0", manager: Any = None):
        self.name = name
        self.version = version
        self._manager = manager
        self._state_file: Optional[str] = None
        # 分离态：插件拿到的 ctx 带一个软件内 root（设计 §4）。
        # 产品态为 None，第三方插件按旧方式工作，不改变任何行为。
        self.root = None
        try:
            from separation import active as _sep_active
            if _sep_active():
                from separation.root import RootContext
                _project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                try:
                    from data_store import get_data_dir
                    _data = str(get_data_dir())
                except Exception:
                    _data = os.path.join(_project, "data")
                self.root = RootContext(_project, _data)
        except Exception:
            self.root = None

    @property
    def fs(self):
        """分离态：软件内文件边界；产品态 None。"""
        return self.root

    @property
    def net_allowed(self) -> bool:
        return bool(self.root and self.root.net_allowed())

    @property
    def self_modify_allowed(self) -> bool:
        return bool(self.root and self.root.self_modify_allowed())

    # ── 权限审计（只 audit，不拦）──────────────────────────────
    def _audit_perm(self, api: str) -> None:
        """调用期权限审计：清单没声明该能力所需权限 → 记一笔 + 首次告警一行。

        **不拦截**：返回值、异常行为都和加审计前一模一样。
        无清单的老插件（declared is None）豁免；测试替身没有审计方法也不影响调用。
        """
        try:
            perm = _PERMISSION_FOR_API.get(api)
            mgr = self._manager
            if not perm or mgr is None:
                return
            dcl = getattr(mgr, "declared_permissions", None)
            rec = getattr(mgr, "record_permission_miss", None)
            if not callable(dcl) or not callable(rec):
                return
            declared = dcl(self.name)
            if declared is None or perm in declared:
                return
            rec(self.name, api, perm)
        except Exception:
            pass

    # ── 日志：优先走主程序统一日志，不可用时退化 print ──
    def log(self, msg: str, level: str = "info") -> None:
        try:
            from bot_core import log as _bot_log  # 惰性导入，调用时主程序已加载
            _bot_log(f"[Plugin:{self.name}] {msg}")
            return
        except Exception:
            pass
        print(f"[Plugin:{self.name}] [{level}] {msg}")

    # ── 只读配置：与主程序同一份合并配置（默认值 ← 程序目录 ← AppData ← env/凭据管理器）──
    def get_config(self, key: Optional[str] = None, default: Any = None) -> Any:
        try:
            from config import load_config
            cfg = load_config()
            return cfg if key is None else cfg.get(key, default)
        except Exception:
            return default if key is not None else {}

    # ── 插件私有 KV 状态：plugins/state/<name>.json ──
    def _state_path(self) -> str:
        if self._state_file is None:
            from pathlib import Path
            base = Path(__file__).resolve().parent  # plugins/
            d = base / "state"
            try:
                d.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            self._state_file = str(d / f"{self.name}.json")
        return self._state_file

    def get_state(self, key: Optional[str] = None, default: Any = None) -> Any:
        try:
            p = self._state_path()
            data = json.loads(open(p, encoding="utf-8").read()) if os.path.exists(p) else {}
            return data.get(key, default) if key is not None else data
        except Exception:
            return default if key is not None else {}

    def set_state(self, key: str, value: Any) -> bool:
        try:
            p = self._state_path()
            data = json.loads(open(p, encoding="utf-8").read()) if os.path.exists(p) else {}
            data[key] = value
            with open(p, "w", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False, indent=2))
            return True
        except Exception:
            return False

    # ── 共享 AI 客户端（由主程序注入）──
    def ai_chat_raw(self, messages: List[dict], tools: Optional[list] = None,
                    max_tokens: int = 800):
        """原始返回，交给调用方自己解包。未注入或失败返回 None。

        `AIClient.call()` 的形状是 `(content, tool_calls, usage)` 三元组。
        需要 tool_calls / usage 的调用方用这个；只要正文用 `ai_chat()`。
        """
        self._audit_perm("ai_chat_raw")
        try:
            ac = self._manager._ai_client if self._manager else None
            if ac is None:
                self.log("AI 客户端未注入", "warn")
                return None
            return ac.call(messages, tools=tools, max_tokens=max_tokens)
        except Exception as e:
            self.log(f"ai_chat 失败: {e}")
            return None

    def ai_chat(self, messages: List[dict], tools: Optional[list] = None,
                max_tokens: int = 800) -> str:
        """调共享 AI 客户端，**只返回正文文本**；失败返回空串。

        为什么在 ABI 层归一化（2026-10-22）：
          `AIClient.call()` 返回的是三元组 `(content, tool_calls, usage)`，
          而这里原来直接透传，等于把"猜返回形状"的活丢给了每个插件。
          结果 proactive_talk 和 qzone 都按 `str` / `dict` 写解包，
          tuple 一路落到最后的 `return ""` —— **模型明明生成了内容，被静默丢掉**。
          症状是「插件装了但永远不产出」「AI 未产出可用消息」，
          日志里没有异常、没有报错，纯靠单步调试才看得出来。

          归一化放在这里，插件就不用各自兼容；需要完整结构的用 `ai_chat_raw()`。
        """
        r = self.ai_chat_raw(messages, tools=tools, max_tokens=max_tokens)
        if r is None:
            return ""
        # 三元组 / 列表 → 取正文
        if isinstance(r, (tuple, list)):
            if not r:
                return ""
            head = r[0]
            return str(head).strip() if head else ""
        if isinstance(r, str):
            return r.strip()
        if isinstance(r, dict):
            for k in ("content", "text", "reply"):
                if r.get(k):
                    return str(r[k]).strip()
        return ""

    # ── HTTP：requests 优先，urllib 兜底 ──
    def http_get(self, url: str, timeout: float = 15, headers: Optional[dict] = None) -> Optional[dict]:
        self._audit_perm("http_get")
        return _http("GET", url, timeout=timeout, headers=headers)

    def http_post(self, url: str, json_body: Optional[dict] = None, timeout: float = 15,
                  headers: Optional[dict] = None) -> Optional[dict]:
        self._audit_perm("http_post")
        return _http("POST", url, timeout=timeout, json_body=json_body, headers=headers)

    # ── 宿主能力：OneBot 调用（ABI v2，由主程序 set_host_api 注入）──
    def _host(self, key: str):
        try:
            return (self._manager._host_api or {}).get(key) if self._manager else None
        except Exception:
            return None

    # ── 统一出口（1.5.10 F1）：插件发消息只准走这里 ──
    def send_text(self, text: str, target: Optional[str] = None,
                  group_id: Optional[str] = None) -> bool:
        """发一条文本，走主程序 outbound 队列（限频/去重/日志都在那里）。

        群聊传 group_id，私聊传 target。宿主没注入时返回 False 并告警 ——
        插件应据此降级，**不要**自己拼 OneBot HTTP（加载期扫描会拒绝）。
        """
        self._audit_perm("send_text")
        fn = self._host("send_text")
        if not fn:
            self.log("send_text 未注入（宿主未提供该能力）", "warn")
            return False
        try:
            return bool(fn(text, target=target, group_id=group_id))
        except Exception as e:
            self.log(f"send_text 失败: {e}", "warn")
            return False

    def send_image(self, file_path: str, target: Optional[str] = None,
                   group_id: Optional[str] = None) -> bool:
        """发图片，走主程序 send_image / send_group_image（压缩、限频、审计）。"""
        self._audit_perm("send_image")
        fn = self._host("send_image")
        if not fn:
            self.log("send_image 未注入（宿主未提供该能力）", "warn")
            return False
        try:
            return bool(fn(str(file_path), target=target, group_id=group_id))
        except Exception as e:
            self.log(f"send_image 失败: {e}", "warn")
            return False

    def send_video(self, file_path: str, target: Optional[str] = None,
                   group_id: Optional[str] = None, thumb: str = "") -> bool:
        """发视频（已有文件/URL，不是 AIGC 生成），走主程序 video 段出口。"""
        self._audit_perm("send_video")
        fn = self._host("send_video")
        if not fn:
            self.log("send_video 未注入（宿主未提供该能力）", "warn")
            return False
        try:
            return bool(fn(str(file_path), target=target, group_id=group_id,
                           thumb=str(thumb or "")))
        except Exception as e:
            self.log(f"send_video 失败: {e}", "warn")
            return False

    def api_call(self, action: str, params: Optional[dict] = None) -> Optional[dict]:
        """调用 OneBot 动作 —— 走主程序唯一出口（含 token 与信任处理）。

        SnowLuma 等驱动提供 184 个动作，标准 OneBot v11 之外的扩展动作
        （send_qzone_msg / set_self_longnick / send_group_ai_record …）也由此调用。
        宿主未注入时返回 None —— 插件应据此降级，而不是抛异常。
        """
        self._audit_perm("api_call")
        fn = self._host("api_call")
        if not callable(fn):
            self.log("api_call 未注入（宿主未提供该能力）", "warn")
            return None
        try:
            return fn(action, params or {})
        except Exception as e:
            self.log(f"api_call {action} 失败: {e}", "warn")
            return None

    def send_group(self, group_id, text: str) -> Optional[dict]:
        """发群消息。

        ★ 1.6.0 刀 5：插件不再直连 OneBot —— 走宿主的 `send_text`（→ 出站队列）。
          返回值形状保持兼容（成功给 {"retcode": 0}），老插件按 retcode 判断不会坏。
        """
        ok = bool(self.send_text(str(text), target=None, group_id=str(group_id)))
        return {"retcode": 0 if ok else -1, "ok": ok}

    def send_private(self, user_id, text: str) -> Optional[dict]:
        """发私聊消息（同样走宿主出口，见 send_group 的说明）。"""
        ok = bool(self.send_text(str(text), target=str(user_id)))
        return {"retcode": 0 if ok else -1, "ok": ok}

    # ── 事件广播：真总线（ABI v2）──
    def emit(self, event_name: str, **payload: Any) -> list:
        """广播事件给其他插件。

        订阅方在自己的 PLUGIN_HOOKS 里声明：
            def on_event(ctx, event_name, payload): ...
        返回 [(插件名, 返回值)]；无人订阅时返回 []。
        """
        if not self._manager:
            return []
        try:
            return self._manager.emit_event(event_name, payload, source=self.name)
        except Exception as e:
            self.log(f"emit {event_name} 失败: {e}", "warn")
            return []


def _http(method: str, url: str, timeout: float = 15, json_body: Optional[dict] = None,
          headers: Optional[dict] = None):
    try:
        import requests  # type: ignore
        kw = {"timeout": timeout, "headers": headers or {}}
        if method == "POST":
            kw["json"] = json_body or {}
        resp = requests.request(method, url, **kw)
        try:
            return resp.json()
        except Exception:
            return {"status": resp.status_code, "text": resp.text[:500]}
    except Exception:
        pass
    try:
        import urllib.request
        import json as _json
        data = _json.dumps(json_body).encode("utf-8") if json_body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", errors="replace")
        try:
            return _json.loads(raw)
        except Exception:
            return {"status": getattr(r, "status", 200), "text": raw[:500]}
    except Exception:
        return None
