# UI 迭代：审计清单、第一批修复与 1.7 方案（2026-12-18）

> 范围：主界面 `webui/webui_artistic_v4.html`（及 v3 对照）、`plugins/**/ui.html`
> 共 27 页（21 个一级插件 + 6 个 ego 子插件页）、`plugins/_ui/kit.css`、
> `webui/plugin-ui.js`、`webui_server.py` 的 `/page` 注入层。

## 1. 审计方法与边界

- 静态扫描：对 27 个插件页做结构体检（体积、内联 kit 版本与 md5、原生弹窗次数、
  viewport/title 等元信息）；对 v4 主界面做结构统计（内联 style、`!important`、
  按钮 `type`、图片 `alt`、重复 id）。
- 现有 UI 测试（`test_design_tokens`、`test_separation_ui_contract`、
  `test_proactivity_panel`、`test_plugins_stub_page`、`test_webui_v4_*`）全部通过；
  其中 Playwright 相关三项在本机因未安装被跳过 → 视觉/几何回归目前没有门禁。
- 本轮未做：真实浏览器视觉走查（无 Playwright）。涉及观感的判断只写「需实测」，
  不冒充已看过。

## 2. 问题清单（按优先级）

### P0 —— 硬伤 / 一致性（本批已修 ✅ 或已立闸）

| # | 问题 | 证据 | 状态 |
|---|---|---|---|
| P0-1 | 插件页内联 `pv-kit` 三版本分叉：18 页同版、`proactive_talk` 旧版、`proactivity` 只有占位符 `/*PV-KIT*/` 无样式、`separation` 仅占位符、6 个嵌套页各自不同 | 内联块 md5 对比 | ✅ 已用 `scripts/inject_ui_kit.py` 全量同步为 `kit.css`，新测试逐字比对 |
| P0-2 | 2 个页面缺 `<meta name="viewport">`（移动端/窄窗缩放错乱）：`capabilities`、`scheduler` | 结构体检 | ✅ 已补 |
| P0-3 | 14 处原生 `alert()`（`chat_style` 6、`ego/chat_style` 6、`scheduler` 2）—— 阻塞、样式与套件不符、与共享 toast 重复 | 全文计数 | ✅ 改为 `EBUI.toast`（无 EBUI 退化 console）；测试禁止裸 `alert(` |
| P0-4 | 原生 `confirm()` 26 处、覆盖 14 页（`这样脆弱的东西` 6、`ego`/`ego.slang_learner`/`slang_learner` 各 3、`qzone` 2、其余 1；`scheduler` 为内联 `onclick` 里的 `if(confirm(...))act(...)`） | 全文计数 | ✅ B2 已改为 `EBUI.confirm`（见 §5） |
| P0-5 | 共享层 `EBUI`（`toast/confirm/refresh`）已注入全部插件页，但 27 页此前**采用数 0** | 关键字计数 | ◐ `toast` 本批开始用；`confirm` 仍 0 |
| P0-6 | v4 主界面 6 张 `<img>` 缺 `alt` | 正则扫描 | ✅ 补 `alt=""`（装饰性预览图） |

### P1 —— 体验 / 交互一致性（下一批）

| # | 问题 | 备注 |
|---|---|---|
| P1-1 | 原生 `confirm` 全部替换为 `EBUI.confirm`（含 `scheduler` 表格内联 `onclick="if(confirm(...))act(...)"`，需拆成异步函数） | 14 页清零后可把「禁裸 confirm」写进闸 |
| P1-2 | 保存/错误反馈不统一：有的页面静默、有的用 `pv-msg` 文案、现在部分用 toast；缺少统一「保存成功 / 失败（原因）/ 重试」模式 | 统一模式 + 文案规范 |
| P1-3 | 加载态/空态/错误态覆盖没有约束（静态计数被 kit 自带类名污染，无法区分「用了」和「仅定义」；需运行时截图或 DOM 断言） | 配合 Playwright 落基线 |
| P1-4 | 页面级元信息虽有，但无统一「页头（标题 + 一句话说明 + 运行状态徽章 + 主操作）」规范；`proactivity` 等页自写 `pa-*` 局部样式 | 统一页头组件/类 |
| P1-5 | 插件页与主界面之间无统一「窗口尺寸 / 主题 / 关闭 / toast 转发」协议（纯 iframe 直载） | 见 1.7 架构 |

### P2 —— 视觉质量 / 可维护性 / 无障碍（持续）

| # | 问题 | 证据 | 处置 |
|---|---|---|---|
| P2-1 | 每页内联一份 ~20KB kit，27 页 ≈ 540KB 重复；`/page` 又注入一份，两处来源 | 文件体积 | 1.7 单一来源方案（见 §4） |
| P2-2 | v4 主界面 296 处内联 `style=""`、31 处 `!important`、194 个 `<button>` 其中 174 个无 `type`（绝大多数在 JS 模板字符串里） | 静态扫描 | 需运行时确认影响（表单提交/语义），列入清理 |
| P2-3 | v4 有 8 组重复 id（`wzCancel`/`wzKey`/`wzModel`/`wzMsg`/`wzProv`/`wzSave`/`wzTest`/`wzUrl`）—— 出现在两个向导模板字符串中，若同时挂载会撞 `getElementById` | 静态扫描 | 改为模板内自管作用域或生成唯一前缀 |
| P2-4 | Playwright 三项 v4 用例本机 skip（`test_webui_v4_geometry/nav_sync/overlap/pages`） | 测试输出 | 装 Playwright 后进 CI，产出截图基线 |
| P2-5 | 视觉创意偏弱：多数插件页 = 面板 + 表格 + 按钮，没有体现各自主题的交互（见 §4 创意清单） | 走查页面结构 | 随批次推进 |

## 3. 本批（批次 1，已完成）改动

- `scripts/inject_ui_kit.py` 同步：27 个插件页内联 `pv-kit` 全部对齐 `plugins/_ui/kit.css`（含 `.eb-select/.eb-toast/.eb-modal` 共用层样式）。
- 原生 `alert` → `EBUI.toast`：`chat_style`、`ego/chat_style`、`scheduler`（3 页 14 处）。
- 补 `viewport`：`capabilities`、`scheduler`。
- v4 主界面 6 张图补 `alt=""`。
- 新增 `tests/test_plugin_ui_consistency.py`（7 条断言）：每页 charset/viewport/非空 title；`pv-kit` 与 `kit.css` 逐字一致；`kit.css` 含共用层三套样式；全部页面无裸 `alert(`；并**只报告**剩余 `confirm` 面（当前 14 页）。
- 注册进 CI `smoke` 列表。

## 4. 1.7 大版本方案（UI 主线）

### 4.1 目标

从「能用的后台页集合」升级为**一套有统一语言、每页各有性格、可度量回归**的插件 UI 体系。

### 4.2 新功能方向

1. **统一插件壳（Shell）**：页头（标题/说明/状态徽章/主操作）、内容区、底部保存栏（有未保存改动才出现）、离开未保存提醒。
2. **EBUI v2 组件层**：`toast / confirm / modal / drawer / skeleton / empty / error(可重试) / segmented / code-editor(textarea 增强)`，全部吃 kit token；页面零自造弹窗。
3. **插件运行状态可视化**：每个插件页有「最近一次动作 / 最近错误 / 预算用量」摘要条。
4. **主题一致性**：沿用 kit v2 暗色暖金 token；不再允许页面新增独立色板（新增 token 先进 kit.css）。
5. **可访问性**：键盘可达（焦点环已有 token）、`aria-*` 补齐、图片 `alt`、对比度达标。

### 4.3 插件互动创意（分插件）

| 插件 | 现在的样子 | 1.7 创意方向 |
|---|---|---|
| `proactivity` | 表单 + 几张数字卡 | 「本轮为什么没开口」时间线：最近 N 次 tick 的挡下原因 / 预算扣减可视化；冷却倒计时环 |
| `group_chat_decider` | 参数面板 | 决策回放卡：最近 N 条群消息的 `observe/skip/reply` 判定与理由（带倒计时可点开），把黑盒决策变可读 |
| `ego · super_memory` | 列表/统计 | 检索解释视图：一次 recall 的候选、向量相似度、命中/丢弃原因；记忆时间轴 |
| `ego · mood_engine` | 开关 + 滑块 | 情绪热力条（近 24h），当前情绪卡（颜色 + 文案 + 触发原因） |
| `vitals` | 病表列表 | 病表卡（发作/恢复时间线），最近一次「她不舒服」的上下文快照 |
| `scheduler` | 表格 | 时间轴/日历视图（视觉化下次触发 + 最近一次执行结果）；confirm 换 EBUI.modal |
| `qzone` | 发说说表单 | 草稿箱 + 历史说说卡片流（配图缩略图 + 点赞/评论数） |
| `bili` | 设置 | 解析卡片预览（视频标题/时长/字幕状态），可粘贴链接即时预览 |
| `slang_learner` | 列表 | 待审黑话卡（来源上下文 + 例句 + 通过/拒绝大按钮，减少 confirm） |
| `chat_style` | 多面板 | 样本台账（学到的口癖/句式），带「哪来的例子」溯源 |
| `separation` | 独立 CRT 风格只读页 | 保留（契约测试锁定），仅补统一页头文案与无障碍 |
| `这样脆弱的东西` | 6 个 confirm | 确认流合一（批量操作一次确认），危险动作统一样式 |

### 4.4 架构升级

1. **kit 单一来源**：`plugins/_ui/kit.css` 为唯一真相源；插件页内联块仅由 `inject_ui_kit.py` 生成（CI 测试已锁定逐字一致）；下一版把「页面只放 `<!--PV-KIT-->` 占位符，`/page` 注入即用」定为主流（去掉 540KB 重复），保留离线自洽为可选构建产物。
2. **`plugin-ui.js` → EBUI SDK**：补 `EBUI.confirm` 使用范例、统一 promise 错误捕获（`EBUI.fetchJSON`），暴露 `data-eb-plugin` 主题类；页面不再手写 toast/confirm/modal DOM。
3. **iframe ↔ 宿主协议**：`postMessage` 统一 `{type: 'eb:resize'|'eb:toast'|'eb:theme'|'eb:close'|'eb:dirty'}`，host 端负责尺寸自适应与未保存提示。
4. **渲染回归**：Playwright 可用后加截图基线（每个插件页 × 3 状态：默认/空/错误）+ v4 几何/重叠/导航用例全开；静态契约测试继续兜底。
5. **配置中心表单由 schema 生成**（v4）：`CFG_OPTIONS` → 控件类型/范围/默认值 → 渲染；减少手写控件与配置漂移。

### 4.5 实施优先级（批次）

| 批次 | 内容 | 状态 |
|---|---|---|
| B1 | kit 同步、viewport、alert→toast、v4 alt、一致性闸 | ✅ 2026-12-18 |
| B2 | 原生 `confirm` 清零（14 页）→ `EBUI.confirm`；`scheduler` 内联 handler 拆函数；加闸禁止裸 `confirm(` | 待做 |
| B3 | 统一保存/错误/加载反馈：EBUI.toast 文案规范 + `pv-skeleton/pv-empty` 用法统一 + 失败重试按钮 | 待做 |
| B4 | 插件页壳：统一页头/保存栏/未保存提醒（先做 `proactivity`、`decider` 两页样板） | 待做 |
| B5 | 插件创意页：`proactivity` 时间线、`decider` 回放卡、`super_memory` 检索解释 | 待做 |
| B6 | 架构：kit 去重 + EBUI SDK + postMessage 协议；Playwright 基线进 CI | 待做 |

### 4.6 验收标准

- 静态：`test_plugin_ui_consistency` 通过且扩展「无裸 confirm」；27 页 `<title>`/viewport/charset 齐全；`pv-kit` 与 `kit.css` 逐字一致（CI 强制）。
- 交互：27 页无 `alert/confirm` 原生弹窗；每个保存动作有可见反馈（成功/失败 + 原因）；未保存离开有提示。
- 视觉：每页有统一页头与状态徽章；不新增独立色板（新 token 必须进 `kit.css`）；Playwright 截图基线通过（待环境具备）。
- 体验：B2–B5 至少各一个样板页完成并经人工截图确认（在 PR/文档留图）。

## 5. 批次 2（B2，2026-12-18 晚）——原生 confirm 清零

- 26 处 / 14 页全部改为 `await ebConfirm(...)`：每页在 `</body>` 前加同一个 6 行
  `ebConfirm(message, opts)` 辅助——有 `EBUI.confirm` 走共享弹窗（Promise<boolean>），
  没有时退化成 `window.confirm`（只剩这一处退化分支）。
- `capabilities.toggleGroup` 改 `async`（原同步 `.then` 风格，内联 onclick 兼容 async）。
- `scheduler` 表格内联 `onclick="if(confirm(...))act('remove',...)">` 拆成
  `delTask(id)` + `_taskNames` 映射（不再把任务名拼进内联属性，顺带消除名字里的引号注入面）。
- `tests/test_plugin_ui_consistency.py` 的 [E] 从「只报告」升级为断言：页面无裸 `confirm(`；
  现有 8 条断言全过。

## 6. 批次 3/4 样板：`proactivity` + `proactive_talk`（2026-12-18 晚）

**先记一个回退**：批次 1 跑 `inject_ui_kit.py` 时，把两页原本写在 `<style id="pv-kit">` 块里的
局部 CSS（`.pa-*` / `.pt-*`）连同 kit 一起覆盖掉了 —— 结果 `.pa-row` 栅格失效、好友勾选行
边框丢失（`.pt-fr` 用的还是 v1 的 `--line/--ink`，在 v2 kit 里未定义）。现在两页局部样式全部
挪到独立的 `<style id="pv-local">`，并改用 `--pv-*` token；一致性测试要求 `pv-kit` 逐字等于
`kit.css`，以后再往 pv-kit 里塞局部样式会被直接拦下。

两页样板的共同改动（B3 反馈规范 + B4 页头壳）：

| 项 | 之前 | 样板 |
|---|---|---|
| 页头 | 只有 `<h1>` + 一句 sub | eyebrow + 标题 + 运行状态 `pv-tag`（ok/bad）+ 右侧「更新于 HH:MM:SS / 刷新」 |
| 加载 | 初始就是「—」「还没有动作」 | 表格初始 `pv-skeleton` 骨架；空态统一 `pv-empty` |
| 读失败 | 只有一行 msg，无法重试 | 顶部错误条 + 「重试」按钮；自动刷新失败也会显形 |
| 保存反馈 | 只有行内 `pv-msg` | 按钮「保存中…」禁用 + 行内 msg + `EBUI.toast`（成功/失败） |
| 未保存 | 无标记；`proactivity` 15s 轮询会**直接覆盖**正在改的表单 | `pv-tag warn`「有未保存改动」；DIRTY 时自动刷新只更状态/最近动作，不碰表单；保存后清 |
| 可访问性 | — | `#msg` 加 `role=status aria-live=polite`；骨架 `aria-label=加载中` |

`proactive_talk` 额外：`list_friends / get_config / get_status` 加 try/catch 与失败 toast；
`probe` 结果 pre 改用 `pt-pre` 类（不再内联写死背景色）；勾选对象/称呼/追加人设变更标 DIRTY。

## 7. 批次 3（B3）反馈统一：共享兜底 + 薄弱页补齐（2026-12-18 晚）

**共享层 `webui/plugin-ui.js`（对全部 27 个插件页自动生效）**

- 包装 `window.fetch`：网络失败 / HTTP ≥400 → 顶部 `EBUI.toast('请求失败…','err')`（同文案 15s、任意错误 3s 内不重复，5s 轮询挂掉不会刷屏）；仍向页面抛错，原 catch 照常走。
- `unhandledrejection` / `window.error` → 错误 toast（过滤 ResizeObserver 噪音）。
- `.pv-msg` 自动补 `role=status` / `aria-live=polite`（已有不覆盖；动态节点经 MutationObserver 补）。

**逐页补齐（筛选条件：无任何失败反馈路径 / 保存无 toast）**

| 页面 | 原状 | 补丁 |
|---|---|---|
| `capabilities` | 无 `#msg`、`call()` 无 try/catch、保存无反馈 | 加 `#msg` + `notify()`（行内 msg + toast）；`call()` try/catch；run/toggleEnabled/toggleGroup 成功/失败提示 |
| `group_chat_decider` | 有 `#msg` 但无 toast | `setMsg` 同时弹 `EBUI.toast`（参与度/参数/模型/启用切换都覆盖） |
| `proactivity` / `proactive_talk` | 见 §6 | 已是完整样板（busy 文案、错误条+重试、脏标记、骨架） |

**剩余（下一批）**：其余 20 余页里只有行内 msg 的，先靠共享层兜底网络级失败；后续再逐页补「保存 busy 文案 / 错误重试条 / 骨架 / 脏标记」，并统一 `setMsg` 双通道（行内 + toast）。

## 8. P1 记录：反馈件逐页补齐（滚动）

> P0 九页已做完整解构皮肤（见 `ui-p0-creative-plan-20261222.md`）；P1 页只补反馈件，不再重做视觉。

| 页 | 日期 | 补了什么 | 顺带修的 bug |
|---|---|---|---|
| `bili` | 2026-12-22 | call() 网络 try/catch（不再抛未捕获）；toast/err 加 role=status/alert；`#err` 内嵌「重试」（解析失败可一键重试）；摘要/起草/执行/扫码/保存设置全部 busy；保存设置校验结果并 toast 成败；抽屉 7 个设置项 → 「有未保存改动」脏标记（保存成功才清）；写能力开关校验结果 | ① 重复 ID：tab 计数 `c-dm`/`c-cm` 与抽屉 checkbox 同名 → `getElementById` 永远拿到前面的 tab 计数 span，**「抓弹幕/抓热评」开关既读不回显也存不进去**；改名 tab 计数 `c-dm-cnt`/`c-cm-cnt`。② `saveCfg` 从不看返回值 → 失败也 toast「设置已保存」 |
| `board_voice` | 2026-12-22 | 强度值初始骨架 + aria-busy；`load-err` + 重试；`#status` 加 aria-live 且 `setStatus` 同步 `EBUI.toast` 双通道；保存按钮 busy；切换时锁 switch 防连点；滑块改动亮「有未保存改动」、保存成功清；重置只改滑块仍标脏；返回按钮去内联 onclick | — |

### P2 · 只读 / 特殊页（2026-12-22）

| 页 | 日期 | 补了什么 | 顺带修的 bug |
|---|---|---|---|
| `humanlike_rhythm` | 2026-12-22 | 四值初值改 `pv-skeleton` + aria-busy；`#load-err` 错误条 + 重试 + `EBUI.toast` 双通道（不再 `.catch(function(){})` 静默吞）；`#status` role=status aria-live、`#updated`、刷新按钮；`get_config` 与 `get_stats` 并行，任一失败即报；返回按钮去内联 onclick；`max_delay < min_delay` 亮「上界 < 下界」标签；删掉停用的 btn-ripple 脚本与规则 | — |
| `ego/humanlike_rhythm` | 2026-12-22 | 重建为 pv-* 壳 + 同一套反馈件（骨架 / 错误条+重试 / toast / aria-live / updated / 刷新）；补「关于这一页」说明 | ① 旧脚本读 `/api/plugins` 的中文键（已启用 / 最小延迟 / 显示输入中 / 逐句延迟 / 已延迟次数），接口实际是英文键、ego 子模块又不在列表 → 六项恒 `--`；改为 `plugin_id='ego.humanlike_rhythm'` 的 `get_config` / `get_stats`。② 「显示输入中 / 逐句延迟」两张卡对应的配置 2026-10-24 已从 config_schema 删除、页面仍留着 → 删卡 |
| `separation` | 2026-12-22 | 保留 CRT 风格（契约 35 条不变）：status 读取失败时状态栏出现 `retry` 按钮，点击重读 status，读成功才启动确认流程（1.5s 兜底保留）；`#state` role=status aria-live、`#termOut` role=log aria-live、`#termIn` aria-label | `audit_ok` 由 false 转 true 后 `DECL` 仍保留 red 类 → 每次 load 先清 `className` |
