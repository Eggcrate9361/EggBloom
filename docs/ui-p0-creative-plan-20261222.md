# P0 九页 · 独立解构创意方案（2026-12-22）

> 适用：`chat_style`、`ego/chat_style`、`qzone`、`schedule`、`vitals`、`web_search`、
> `scheduler`、`group_chat_decider`、`capabilities`（P0 清单 9 页）。
> 目标：每页一个**独有、可辨识、可验收**的解构动作；同时把 B3/B4 反馈件
> （骨架 / 错误条重试 / 忙 / 脏 / toast / aria）一并纳入验收。

## 0. 总则（每页都必须满足）

**设计语言（继承 kit v2 + v4 的解构主义资产）**

- 色：只用现有 `--pv-*` token（暖黑 surface 阶梯 + 米金 gold + ok/warn/bad 三个语义色）。
  **不新增色系**；半导体红/绿/蓝等只可来自语义色 token。
- 字：正文继续 `--pv-font`（12px 网格）；**展示/印章/编号**才用像素字体
  （`webui/fonts/fusion-pixel-12px-sc.woff2` / `silkscreen-latin-400` / `press-start-2p-latin-400`，
  经 `/fonts/…` 静态路由可达，`_STATIC_EXTS` 含 woff2）。数字一律 `tabular-nums`。
- 形状语言：**反四角对称**——缺角、错边、出血、切口、穿孔、套印虚影，取代「统一圆角卡片流」。
  阴影只允许 kit 现有 `--pv-shadow`，禁止发光（glow）/霓虹/渐变按钮。
- 动效：只用 `transform/opacity`，150–300ms `--pv-ease`；`prefers-reduced-motion: reduce`
  时全部停（保留静态构图）；不用 3D 库/不受控动画。
- 低密度、留白要「破」不要「满」；每页只允许一个主签名动作 + 一个副母题，其它一律克制。
- 响应：`max-width:720px` 必有一列退化规则；触控目标 ≥ 36px。
- 每页根元素加 `data-plugin="<name>"`；解构装饰只从共享 `kit.css` 的 `.pv-deco` 基线 +
  每页独立 CSS 读取（放在 `pv-local`，不得进 `pv-kit`）。

**红线（不做）**

- 不做赛博/科幻：无霓虹发光、无扫描线全屏扫描、无「AI 大脑」抽象图。
- 不堆装饰性图表（装饰用线段/圆/十字/切口/穿孔即可；数据图必须是真数据）。
- 不魔改功能：P0 只改「形与态」+ 反馈件；不改接口参数、`data-c` 键名、动作名。
- 不用外部 CDN/库；不引 `alert/confirm`（沿用 `ebConfirm`）。
- 九页**签名动作不得雷同**（见 §2 对照表，验收时逐项比对）。

**每页同时交付的反馈件（P0 缺项）**

- `#msg` 行内 + `EBUI.toast` 双通道；`role=status aria-live=polite`。
- 初始骨架（`pv-skeleton` 条 / 占位块），失败 → `pv-err` 错误条 + `重试`。
- 动作按钮 `busy`（`…中` + disabled）。
- 表单型页（chat_style ×2、qzone）加「未保存」`pv-tag` 脏标记；立即提交型页不加脏（说明见各页）。

**统一验收口径（每页）**

1. 静态：`test_plugin_ui_consistency` 通过；内联脚本 `node --check` 通过；无新裸 `alert/confirm`；
   `pv-kit` 与 `kit.css` 逐字一致（局部样式在 `pv-local`）。
2. 交互：初始骨架 → 成功内容；断网/接口 500 时出现错误条 + 重试可恢复；
   每个动作有 busy + 成功/失败反馈（行内 + toast）。
3. 视觉：该页「签名动作」截图可见且不易与其它 P0 页混淆；正文对比度不降；
   `prefers-reduced-motion` 下无动画；720px 宽不横向溢出、不出遮挡。
4. 阻止回归：原有用例（`test_proactivity_panel`/`test_bio_rhythm` 等涉及其它页的不动）。

---

## 1. 九页逐页方案

### P0-1 `chat_style` —「采样胶带 Tape Deck」

- **签名动作**：**横向切片错位**。所有「样本 / 口癖」以被剪下的胶带条呈现：奇数行
  `margin-left:-8px; rotate(-0.8deg)`，偶数行 `margin-right:-8px; rotate(0.8deg)`；
  保存后该条「贴上」抖动一次（只播 1 次 `transform` keyframe 180ms）。
- **布局**：三分区不再等宽：输入 47% / 样本 60%（右出血压边）/ 特征 100%，用切口
  `clip-path` 在 feature 条上做「撕口齿」；h1 右边做撕裂缺角（不是完整矩形）。
- **组件**：textarea 做成「待贴纸带」（左缘 3 个圆孔，穿孔用 radial 点，不是图片）；
  「学习目标用户」chips 是带胶带尾的标签；`#feats` 表改为打字机纸条（每行底部 1px 虚线）。
- **字**：`FusionPixelSC` 只用于 `h1` 与「已提取风格特征」小标题；数字/ID `Cascadia Mono`。
- **只此一页**：不允许别的页使用「斜胶带条 / 齿状撕口」。
- **验收补丁**：脏标记监听 targets/samples/memoryUserId；四个提交按钮 busy；`#feats` 骨架；
  `api()` try/catch；load 失败 `pv-err` + 重试；头部 `#updated` + `#refresh`。

### P0-2 `ego/chat_style` —「错版重印 Misprint Archive」

- **签名动作**：**双色套印错位 + 四角对位十字**。全页标题与关键标签用
  `text-shadow: 1.5px 0 0 var(--pv-gold-soft), -1.5px 1px 0 rgba(217,123,108,.28)`
  模拟印刷网版偏色；页面四角用 1px CSS 对位十字（crop marks）；盖章式斜标签
  「ARCHIVE · 错版重印」`rotate(-3deg)` 描边 `pv-tag`。
- **布局**：整页「印歪」——所有 panel 左缘共享一条 1px 竖线（guide），但每块相对它偏移
  `2px/6px` 不等；一列「档案号」竖排在右侧（`writing-mode:vertical-rl`，mono 小字）。
- **只此一页**：套印虚影、对位十字、竖排档案号；无胶带无拍立得。
- **差异保证**：与 P0-1 并排：P0-1 是「横切胶带」，P0-2 是「整页印歪的旧档案」。
- **验收补丁**：同 P0-1 的反馈件 + 补 `#msg`（现无行内 msg）；与 P0-1 同一脚本同步，但
  CSS 只此页特征。

### P0-3 `qzone` —「说说票根墙 Tear-off Wall」

- **签名动作**：**拍立得式拼贴 + 右缘竖向票据栏**。左 2/3 内容板、右 1/3 一列竖贴
  「票根」（`writing-mode:vertical-rl` 的 "QZONE / 说说 / 限额 / 人设" 导览签，
  `sticky top:16px`，每签顶部 2 个圆孔）；发布预览 = 拍立得卡（白边不可加色 → 用
  `--pv-line-2` 宽边 + 底部签名位），确认按钮做「印章」：按下时 `scale(.96)` + 文字从
  「确认发布」变「盖印中…」。
- **布局**：日志从表格改**错落堆叠墙**：每张 240–320px 不等宽、`rotate(-1.4deg..1.4deg)`、
  右上角 1px 半透明胶带条；空态 = 一张「空相纸框」`pv-empty` 带斜贴胶带。
- **只此一页**：拍立得卡、立体胶带、竖向右票根栏；不出现胶带sample条（P0-1 的齿状）→
  胶带在此为**平贴短条**（形状区分：短、横、在卡片顶角）。
- **验收补丁**：`setMsg` 双通道 + toast；`call()` try/catch；load 错条 + 重试；`#log` 骨架；
  发布/保存人设/重置 busy；persona 输入脏标记；head eyebrow + 更新/刷新。

### P0-4 `schedule` —「穿孔时刻带 Punch-tape Timetable」

- **签名动作**：**贯穿全页的「现在」缝线 + 7 列竖挂纸条**。`#now-line` 一条 `--pv-bad`
  1px 横线 + 左侧断点圆（不整圆，右侧缺口），随每分钟 `translateY` 滑到当前时段；
  周表 7 列为 7 条**不等长**竖纸带（`clip-path` 底缘半圆齿孔），今天列反白
  （`--pv-ink` 底 + `--pv-bg` 字）。每节课是纸带上的**插条卡**: 偶数课从顶插入、
  奇数课从压在纸带左/右——即「插片」不对称。
- **表单**：「加一条」是一张 320px 窄收据（锯齿底、虚线撕口、右下角盖「添加」小章）；
  例外日期做成贴在收据后面的「便签条」。
- **只此一页**：竖纸条、缝线（spike）与收据；不与 P0-7（车票横带）共用形状。
- **验收补丁**：`call()` try/catch + load `pv-err` + 重试；`#week`/`#entries` 骨架；
  add/add-exc busy；`setMsg`→双通道；head 更新/刷新；`prefers-reduced-motion` 缝线静止。

### P0-5 `vitals` —「病历斜片 Torn Chart」

- **签名动作**：**斜向错缝的病历卡 + 断角诊断戳**。8 张病卡不是等距网格：奇数列下移
  0、偶数列下移 24px，卡片顶缘 3 个打孔（CI: 半径 2 的圆）；发作中的卡片
  `clip-path` 缺右上角并叠一枚 `发起中` 红/金 `pv-tag` 斜盖（rotate -6deg）。
  趋势图保留（真数据），网格线加密到 3 条、曲线抖动为断续（stroke-dasharray 4 2），
  保持 `pv-chart` 容器；不新增任何装饰图。
- **右栏**：「当前发作 / 此刻的表现」做成一张竖排「诊断联」窄条（`vertical-rl` 标题
  "VITALS · 诊断联"），底部撕裂边 `clip-path`；无发作时是「空诊断联」虚线框 `pv-empty`。
- **只此一页**：斜缝、打孔病历、诊断联；不使用竖票根栏（P0-3）。
- **验收补丁**：`call()` try/catch + load 错条/重试；`#cards` / `#events` 骨架；
  reset busy + toast；`setMsg` 双通道；head 更新/刷新。

### P0-6 `web_search` —「检索爆炸图 Exploded Layers」

- **签名动作**：**三层斜向爆炸分层**。三块主 panel 沿 45° 拉开
  （`transform: translate(16px,-12px)` 依次递增 1 层），每层只露 2px 顶边
  `--pv-line-2`，层间用编号 `01/02/03`（`Press Start 2P` 12px，靠左竖排）——
  对应「DeepSeek 原生 → 自家抓取 → 结果合并」。
- **母题**：被审查的域名——黑名单列表每条是一根**遮盖条**：文字可用，但底衬
  `repeating-linear-gradient(135deg, rgba(217,123,108,.25) 0 6px, transparent 6px 12px)`
  斜纹警示（红笔划线感），仍然可编辑；开关用**拨杆**（双段轨道 + 方块打点，不用 switch 圆滑滑块）。
- **只此一页**：爆炸分层 + 遮盖条 + 拨杆；无表格拼贴。
- **验收补丁**：`call()` try/catch；`load/loadEngines/loadRecent` 统一 try/catch → 错误条 + 重试；
  每个 toggle / 保存按钮 busy；`setMsg` 双通道；`#engines`/最近表骨架；head eyebrow/更新/刷新。

### P0-7 `scheduler` —「流水车票 Task Tickets」

- **签名动作**：**水平流水线 + 阶梯车票**。列表不是 table：每行一张车票
  （左缘 2 个孔、`clip-path` 右端票根切口），第 n 张相对左缘阶梯缩进
  `(n%4)*12px`（形成 45° 流水线错位）；启用=孔未撕（`--pv-ok` 实心孔），停用=孔被撕缺口
  （空孔 + 斜划线）；「立即」=票根上的圆戳「执行」；状态用 3/4 断圆环（`conic-gradient`
  只画弧，**不是实心点**，仅此页）。
- **添加区**：一张「空白车票」表单（宽 360，虚线孔），提交按钮在票根上；
  提交后车票「飞入」列表一次 160ms。
- **只此一页**：孔+塞、阶梯缩进、断圆环；不出现竖纸条/缝线（属 P0-4）。
- **验收补丁**：`call()` try/catch + load 错条/重试；加 `#msg`（行内，现只有 toast）；
  add/act/delTask busy；toast 成功/失败；`#list` 初始骨架；head 更新/刷新 + eyebrow。

### P0-8 `group_chat_decider` —「空气试读卷 Marked Paper」

- **签名动作**：**微倾试卷 + 红/金批改笔迹**。最近决策列表 = 一叠试卷条
  （`rotate(-0.6..0.6deg)`，左侧**出血**到 panel 外约 -8px，压一条 3px `--pv-bad` 批改边线）；
  每条不是表格行——是「试读题」：原话引用（mono 斜体、左边一条金竖线）→ 动作是
  **批改戳**：「放行」双圈 `OK`、「观察」划横线 + 秒数、「跳过」打叉 `×`（都用 1px 线，
  纯 CSS，不用 emoji）。置信度 = 铅笔涂卡：5 个 10px 方格，前 ⌈conf×5⌉ 格填金；
  原因是一行**卷边旁注**（`rotate(-1deg)` 小字）。
- **参数区**：不再是表格——变成「填空考题卡」：数值输入是一条 `border-bottom` 填空线
  （不是方框 input），保存按钮斜盖章“交卷”；参与度做成 4 枚**等级印章**（选中上浮 2px 并反白）。
- **只此一页**：试卷条、批改戳、涂卡方格；不出现车票孔/纸张胶带。
- **验收补丁**：`call()` try/catch + load 错条/重试（5s 轮询失败静默不重复弹 toast）；
  参数与模型保存 busy；参数 input 命中 DIRTY（轮询只 `loadRecent` 不覆盖）；
  `#recent`/`#params` 骨架；head eyebrow + 更新/刷新；`#msg` 仍双通道。

### P0-9 `capabilities` —「配线架 Patch Bay」

- **签名动作**：**孔阵 + 手绘折线电源线**。分组开关 = 一排 Φ8 **插孔**（未启用：1px 空心
  圆；启用：实心 `--pv-gold` + 内部 2px 十字），从启用孔拉出一条 1px `--pv-line-2` 折线
  沿网格连到右边「总线竖条」；页面左缘 12px 宽的竖槽（`--pv-surface-3`，只有此页）。
- **母题**：动作表是**针式打印纸**（`repeating-linear-gradient` 横向点阵 1px + 左侧孔边），
  行悬停时整行右移 2px（纸张被拖感）；`out` 结果区 = 一张连打纸（mono，带左右孔边）。
  执行按钮右下缺角（`clip-path`）；鼠标 hover 出现 1px 涟漪（仅 border 扩散一次）。
- **只此一页**：插孔/配线槽/连打纸；无卡片斜片。
- **验收补丁**：head eyebrow + 更新/刷新；load 失败 `pv-err`（保留 warnbox 作细节）+ 重试；
  `#rows` 初始骨架；执行按钮 busy；保留本轮已补的 `#msg`/`notify`/`aria`。

---

## 2. 九页签名对照（防雷同，验收逐项比对）

| # | 页面 | 主签名动作（只此一页） | 副母题 | 禁止出现 |
|---|---|---|---|---|
| 1 | chat_style | 斜向胶带条 | 撕口 / 穿孔纸带输入 | 拍立得、车票孔 |
| 2 | ego/chat_style | 双色套印虚影 + 对位十字 | 竖排档案号 | 胶带条、折线 |
| 3 | qzone | 拍立得拼贴 + 右缘竖票根栏 | 胶带短条 | 锯齿票根、插孔 |
| 4 | schedule | 「现在」缝线 + 7 列竖挂纸条 | 收据式添加单 | 横车票、诊断章 |
| 5 | vitals | 斜缝病历卡 + 断角诊断戳 | 竖排诊断联 | 竖票根栏、折线 |
| 6 | web_search | 三层爆炸分层 | 斜纹遮盖条 + 拨杆 | 试卷批改、孔阵 |
| 7 | scheduler | 阶梯车票 + 断圆环 | 孔/塞状态 | 竖纸条、缝线、折线 |
| 8 | group_chat_decider | 微倾试卷 + 批改戳 | 铅笔涂卡方格 | 车票孔、斜纹遮盖 |
| 9 | capabilities | 插孔 + 配线槽 | 针式连打纸 | 试卷条、竖纸条 |

---

## 3. 实施切片（每页一 commit，便于验收）

1. **共享前置**：`kit.css` 里加 `.pv-err`（错误条，含 `[hidden]`）、字体 `@font-face`
   （只在展示字体使用的页面按需引）；`inject_ui_kit.py` 同步 27 页；新增
   `tests/test_ui_creative_signature.py`：每页根有 `data-plugin`、9 页各有其签名 class/属性、
   9 个签名互不重复（关键词扫描）；`#msg` ia 属性、无裸 alert/confirm 继续断。
2. 逐页提交：`chat_style` → `ego/chat_style` → `qzone` → `schedule` → `vitals` →
   `web_search` → `scheduler` → `group_chat_decider` → `capabilities`；
   每页提交含：局部 CSS（`pv-local`）、HTML 结构增量、JS 反馈件（busy / toast / err / 骨架 / 脏）。
3. 每页跑：`node --check`（内联脚本）；`test_plugin_ui_consistency`；视觉截图（Playwright 可用时）
   → 存入 `docs/screenshots/p0-<page>.png` 对照验收。

## 4. 验收清单（合并版）

- [ ] 九页逐页截图：签名动作与 §2 一致、互相一眼可区分
- [ ] 九页 720px 宽不横向滚动、无遮挡；`prefers-reduced-motion` 无动画
- [ ] 每页：初始骨架 → 内容；断接口 → 错误条 + 重试；动作 → busy + 行内 + toast
- [ ] 表单页有「未保存」标记，保存后清；立即型页面无脏标记
- [ ] 只使用 `--pv-*` 色板；无 glow/渐变按钮；像素字体只出现在展示位且 12px 网格
- [ ] `test_plugin_ui_consistency`（含新签名测试 9 页不雷同）通过
- [ ] 无功能回归：各页原有动作、`data-c` 键、接口参数、既有测试全绿

## 5. 实施进度（滚动）

| 项 | 状态 | 备注 |
|---|---|---|
| 共享前置：`kit.css` 字体 `@font-face` + `.pv-pix*` 类 + `.pv-err` 错误条 | ✅ 2026-12-22 | `inject_ui_kit.py` 同步 27 页；`pv-kit` 仍逐字等于 kit.css |
| 新测试 `test_ui_creative_signature` | ✅ | 已登记页：data-plugin / pv-local / 签名 class 全在 / 不串场 / 未登记禁止 |
| P0-1 `chat_style`「采样胶带」 | ✅ | data-plugin=chat_style；cs-tape/cs-feat/cs-chip/cs-deco/cs-band；骨架+错误条重试+toast+busy+脏标记 |
| P0-2 `ego/chat_style` | ✅ 2026-12-22 | 「错版重印」：data-plugin=ego/chat_style；mrp-sheet/mrp-spine/mrp-crop/mrp-ghost/mrp-stamp/mrp-block/mrp-feat/mrp-chip；补 #msg、错误条重试、骨架、busy、脏标记；旧旧类名 wrap/panel 全换 pv-* |
| P0-3 `qzone`「说说票根墙」 | ✅ 2026-12-22 | 拍立得拼贴 qz-polaroid/qz-tape、右缘竖票根导航 qz-rail/qz-ticket（锚点跳转）、日志改 qz-wall 拼贴、预览=打样拍立得+盖章按钮 qz-stamp-btn；补 #msg+toast/错条重试/骨架/忙/人设脏标记 |
| P0-4 `schedule`「穿孔时刻带」 | ✅ 2026-12-22 | 现在缝线 sch-stitch（按当前时刻落位 + 每分钟走）+ 7 列竖挂纸条 sch-strip（顶缘穿孔/底缘锯齿/参差垂下/今天反白）；添加=窄收据 sch-receipt + 虚线撕口；补更新/刷新、错误条重试、骨架、忙、双通道 msg |
| P0-5 `vitals`「病历斜片」 | ✅ 2026-12-22 | 斜缝病历卡 vt-cards/vt-card（顶打孔、偶列下移 24px、发作切角+斜盖戳 vt-stamp）、心电笔迹 vt-lead（幅度编码数值、按病名定形）、竖排诊断联 vt-slip、描图纸断墨趋势 vt-chartpaper、骨架/err/重试/busy/toast |
| P0-6 `web_search`「检索爆炸图」 | ✅ 2026-12-22 | 三层斜向爆炸分层 wse-stack/wse-l1..l3 + 01–03 像素编号；拨杆开关 wse-lever/wse-sw/wse-knob；斜纹遮盖条黑名单 wse-redact + 计数；骨架/err/重试/busy/双通道 msg/词表与结果层脏标记（load 不覆盖编辑中字段） |
| P0-7 `scheduler`「流水车票」 | ✅ 2026-12-22 | 阶梯缩进车票 tk-belt/tk-ticket（第 n 张左移 (n%4)*12px、左缘打孔条+tk-hole 实心/空孔斜痕、右端票根 tk-stub+tk-punch 圆戳「立即」、3/4 断圆环 tk-ring）；新建=空白车票 tk-blank；骨架/err/重试/busy/双通道 msg |
| P0-8 `group_chat_decider`「空气试读卷」 | ✅ 2026-12-22 | 最近决策=微倾试卷 gd-sheet（±0.6°、左边红线出血）+ 批改戳 gd-mark（放行双圈/跳过×/观察下划线+秒数）+ 置信度铅笔涂卡 5 格 gd-bub；参数=填空考题卡 gd-exam/gd-line；参与度=等级印章 gd-seal（反白上浮）；骨架/err/重试/busy/双通道 msg/参数脏标记（轮询不覆盖） |
| P0-9 `capabilities`「配线架 Patch Bay」 | ✅ 2026-12-22 | 插孔按钮 pb-jack/pb-hole（未启用空心环→启用实心金+2px 十字）；启用孔 SVG 折线 pb-cables 拉向右缘总线 pb-bus（随 resize 重算）；左缘 12px 配线槽 pb-lane；动作表/结果=针式连打纸 pb-paper/pb-out；骨架/err/重试/busy/双通道 msg/参数输入跨 8s 轮询保留（修原轮询清空参数） |

**P0 九页收官（2026-12-22）**：9/9 完成；共用 `kit.css` 字体 + `.pv-err` + `[hidden]`；`test_ui_creative_signature` 330 条钉住九页签名互不串场；9 页反馈件（骨架 / err+重试 / busy / 双通道 msg / 脏或说明 / esc）齐全。下一阶段：B3 其余页（P2 只读位）与 1.7 大版本方向。
