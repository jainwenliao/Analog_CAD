# Analog_CAD · Liquid Glass Workspace

基于 **PyQt5** 的液态玻璃桌面应用，仅在 **Linux** 环境运行（X11 / Wayland）。
把原 `AnalogCAD` 的标题栏与主页面**合并为同一块玻璃表面**，并在其上提供等宽可折叠导航与可实时切换的十四套主题。
窗口作用域的主题/QSS 只作用于本 app 的组件树，可安全嵌入其他 PyQt 应用。

---

## 1. 十四套风格（10 套亮色渐变 + 4 套深色）

| 主题 | 基调 | 渐变/强调色 | 说明 |
| --- | --- | --- | --- |
| `paper` 云白（默认） | 明亮磨砂白 | `#FBFDFF → #DCEDEF` / `#0E9488` | 薄荷 + 天青 + 丁香三色光斑 |
| `mint` 淡绿 | 亮 | `#F4FDF9 → #B7E9DA` / `#0E9F6E` | Mint whisper / Mint cream |
| `ocean` 晴空蓝 | 亮 | `#F2FAFF → #A9D4FA` / `#0061D5` | Apple Liquid Glass 晴空蓝 + 青/品红光斑 |
| `lilac` 淡紫 | 亮 | `#FAF8FF → #F4DEEE` / `#7C56D8` | Lavender mist / Lilac dawn |
| `candy` 棉花糖 | 亮 | `#FFF7FB → #DCEBFB` / `#C0458A` | Cotton candy / Lilac dawn |
| `sakura` 樱花奶油 | 亮 | `#FFFCF7 → #E4EEFB` / `#CE628D` | Cream peach / Butter / Sakura |
| `sage` 鼠尾草 | 亮 | `#FCFDF6 → #C8D8A8` / `#5B7A4C` | Sage & Stone / Moss Garden 暖灰绿 |
| `slate` 雾霭蓝 | 亮 | `#FAFCFF → #C8D8EC` / `#3F6F9E` | Sage Wisdom 中性冷灰蓝 |
| `lagoon` 湖青薄荷 | 亮 | `#F3FDFB → #A6E4E6` / `#0E8C86` | Forest Mist + Neo Mint 青绿光斑 |
| `clay` 陶土暖砂 | 亮 | `#FDFAF5 → #E4C7AE` / `#B0603F` | Warm Minimalism + Clay Terracotta |
| `graphite` 石墨 | 深色 | `#090B0F → #161C24` / `#5AA7FF` | 冷调蓝，长时间看图纸不刺眼 |
| `violet` 深夜紫 | 深色 | `#0A0813 → #1A1630` / `#A78BFF` | 保留原紫罗兰气质，去掉霓虹感 |
| `aqua` 极光青 | 深色 | `#04100F → #0B2426` / `#4FE3C1` | 薄荷青，适合放大量状态色 |
| `mocha` 深焙摩卡 | 深色 | `#171412 → #2B2420` / `#E3A96F` | Material 3 暖中性深色 + 暖金强调 |

亮色风格全部带渐变：4–5 段天空渐变 + 三色 bokeh 光斑（mesh gradient）+ 有色彩倾向的上下玻璃面渐变，
主按钮使用三段 accent 渐变。配色参考 Apple Liquid Glass (WWDC25)、Glassmorphism Blue、
thegradients.com、colorscreens.com pastel gradients、screensnap.pro、pixocraft，
以及 2026 趋势色板（ColorFYI、ColorPalettePicker Trending Palettes、Chroma Creator
Trending Colors、ColourPilot UI Color Trends）。新增的五套配色刻意填补原有色系之外的
暖灰绿 / 中性冷灰蓝 / 青绿 / 暖砂 / 暖中性深色。
深色四套共享同一套对比度预算：**中性深色画布 + 高亮文字（`#E8EDF4` 级）+ 一个强调色**。
亮色风格的悬浮态叠加白色高光、下拉框/菜单使用近白不透明底色，状态色统一取自全局状态配色表。

液态玻璃材质（对齐 Apple WWDC25）：玻璃填充从旧的 `0.30/0.46/0.70` 降到 `0.20/0.32/0.52`
的近奶白薄层，让下方高饱和光斑真正透过面板；背景模糊后用 screen 混合做 `brightness(1.06)`
式提亮（`painter.sample_backdrop`），并为卡片/液滴叠加 135° 斜向高光（`draw_glass`）。

共同材质语言：半透明磨砂底 + 背景模糊采样 + 不对称镜面高光描边 + 顶部内高光 + 135° 斜向光泽 + 极轻外发光；
**窗口本身是直角的**（无外边距、无大圆角光晕），圆角只出现在卡片与胶囊控件上。

切换方式：标题栏右侧单枚风格按钮（菜单按亮/暗分组，可选全部 14 套）/ `Settings` 页下拉框 /
`--style` 命令行参数 / 数字键 `1`–`9` 与 `0`（覆盖前 10 套，其余从主题菜单选，
`Ctrl+K` 回欢迎页，`Ctrl+Q` 退出）。
设计预览：`preview/index.html`，`preview/*.png` 为 PyQt5 实际截图。
早期菜单栏的做法与调研见 `MENUBAR.md`（现行版本已移除顶部菜单栏）。

## 2. 运行（Linux）

```bash
# 系统依赖（Debian/Ubuntu 系示例）
sudo apt install python3-pyqt5 python3-pyqt5.qtsvg \
                 libxcb-xinerama0 libxkbcommon-x11-0 fonts-noto-cjk

# 或者用 pip / venv
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

chmod +x run.sh app.py
./run.sh                    # 使用保存的风格（默认 paper / 云白）
./run.sh --style ocean      # 晴空蓝渐变
./run.sh --style sakura     # 樱花奶油渐变
./run.sh --style graphite   # 石墨深色
./run.sh --no-animation     # 静态光带（低负载机器）
./run.sh --selftest         # offscreen 自检：构造全部 19 个页面
```

Wayland 会话自动使用 `wayland` 平台插件，X11 使用 `xcb`；可用 `QT_QPA_PLATFORM` 覆盖。
配置保存在 `$XDG_CONFIG_HOME/analog_cad/setting.json`（默认 `~/.config/analog_cad/setting.json`）。
所有源码为 UTF-8 + LF，脚本带 `#!/usr/bin/env python3` / `#!/usr/bin/env bash`，无 Windows API、无盘符路径、无 `Microsoft YaHei`。

## 3. 架构

```
Analog_CAD/
├── app.py                 # 单文件入口：窗口/导航/标题栏 + AnalogCadApp 控制器 + runGUI() + 自检
├── run.sh                 # Linux 启动脚本
├── requirements.txt
├── RESEARCH.md            # 开源液态玻璃实现调研报告
├── MENUBAR.md             # 带子菜单的菜单栏：开源做法 + 本项目落地
├── preview/               # 设计预览 (index.html) + 三主题实拍截图
├── glass/                 # 液态玻璃组件库（可独立复用）
│   ├── theme.py           # 十四套设计令牌(含渐变) + GlassThemeManager + 窗口作用域 QSS
│   ├── painter.py         # draw_glass 材质合成 / 背景模糊采样 / 玻璃立方体
│   ├── background.py      # LiquidBackdrop：世界背景 + 共享模糊图 + 动画
│   ├── base.py            # GlassMixin：状态机与 paintEvent 分层
│   ├── native_style.py    # apply_native_style：原生 Qt 控件的主题化 QSS（可复用）
│   └── widgets.py         # 每个 Qt 组件对应的 Glass 组件
├── core/                  # 业务逻辑（从 func/ 迁移、Linux 化）
│   ├── settings.py        # XDG 设置存储
│   ├── process.py         # /proc 进程树 + SIGTERM/SIGKILL + bkill
│   ├── icons.py           # SVG 图标单色化 + 主题着色
│   ├── workspace.py       # 9 个分组 / 19 个页面定义
│   ├── monitor_config.py  # 监控面板全局风格配置（配色/透明度/圆角/阴影/状态表/定时器）
│   ├── task_model.py      # 任务数据模型 + LVS 失败→PEX 跳过规则 + 外部推送接口
│   └── logtail.py         # 日志增量读取（轮转 / 截断 / 文件不存在处理）
├── pages/                 # welcome / monitor(上任务+下日志) / flow 兼容 shim / chat / settings / placeholder
├── vir/pv/pex.py          # PEX 单文件工具：非 Qt 后端 + 液态玻璃前端（原版路径布局）
└── icon/                  # 290 个 SVG 图标（145 个名字 × light / dark 两套）
```

## 3. 主界面结构

```
┌ 标题栏 ── logo · 名称 │ 风格按钮（Paper / 云白 ▸）│ — □ × ┐
├ 导航 ────┤ 页面                                            │
│ MODULES  │  ANALOG DESIGN WORKSPACE                       │
│ ▸ Welcome│  ┌ hero ────────────────┐  ┌ workflow ┐       │
│ ▸ Verify │  └────────────────────┘  └─────────┘       │
│   ▸ 子项 │  QUICK ACCESS  ·  6 个液滴玻璃卡片             │
│ ▸ Setting│                                              │
├ 状态栏 ── Ready · Version 0.3.0 ───────────── ↘ 可调窗口 ┤
```

- **直角窗口**：`LiquidGlassWindow` 外边距为 0，`GlassShell` 半径为 0，不再画窗口级多层外发光；
- **山形品牌图标**：标题栏 logo 与窗口/任务栏图标统一用 `mountain-sun`（`GlassIconProvider.APP_ICON_NAME`）；
  `app_icon(theme)` 只画山形勾勒线、无底色无边框，线色取当前主题 accent 并生成 16–128px 多尺寸 QIcon，
  切主题时随窗口同步换色，只设在本窗口上、不碰 `QApplication`；
- **艺术字标题**：`GlassBrandTitle` 自绘 "Analog CAD" 字标，三版风格由 `VARIANT` 切换
  （`mixed` 衬线斜体 + 几何大写 / `tracked` 全大写宽字距 / **`script` 流线书法体，用户选定**）。
  当前用 `script`：`Z003 [urw]` Chancery 书法体，「Analog」21px +「CAD」16px 大小混排，
  字距 1.2px；只有墨色被着色且取 `current_theme(self).accent_a`，与山形 icon 完全同色，
  `refresh_icons()` 时同步重绘；无底色、无描边、无边框；
- **一个风格入口**：标题栏只留一枚 `GlassButton`（调色板图标 + 当前主题 + 箭头），点击弹 `GlassMenu`；
  菜单用 `QActionGroup` 保持勾选同步，且不 link 到 Setting 页；
- **导航**：11 个等宽 `GlassNavDroplet` 主 item，9 个带 1 个可折叠 `GlassNavChild`，默认折叠、展开互斥；
  Welcome / Setting 无子项，Setting 固定在滚动区外最下方；左右区域分隔条可拖动，右下角 grip 可缩放窗口；
  子项按 2025 侧栏子菜单调研（Linear / Vitrine workspace sidebar、Winnipeg DS、CSS 树形导航）落地：
  26px 缩进 + 细引导竖线/弯头/节点圆点 + 仅 hover/激活时出现的磨砂玻璃胶囊 + 2px 强调色竖条，
  标签为 13px Medium（与主 droplet 同字号）+ 0.3px 字距，静止态用 86% text 墨色、激活用 heading 色 +
  DemiBold，层级靠墨色与胶囊而非缩小字体；父级 droplet 保持选中形成 "Verify & RC / PEX" 路径；
- **图标**：所有 SVG 在加载时统一"单色化"（`core/icons.py: _mono()`），并按 `accent_for(name)` 稳定哈希取多彩低饱和色。
  线性图标统一 24×24 / `currentColor` / 1.8px 圆角描边，dark 套带 `darkGlow` 滤镜；含山景系列
  （mountain / mountains / mountain-sun / snow-peak / hill / sunrise-hills）与自定义重写原生组件所需图标：
  文件管理（file / folder-open / save / trash / upload / download / archive …）、作业提交与结束
  （submit / play / pause / stop / job-done / job-fail / job-queue / hourglass）、勾选框
  （square / check-square / minus-square / dot-square / radio-off / radio-on）、下拉框
  （chevron-up / chevron-left / caret-down / selector / dropdown / spin-arrows）。

### 材质管线（调研结论落地）

开源实现（CSS `backdrop-filter: blur() saturate()`、QFluentWidgets 的 acrylic brush、
PyQt-Frameless-Window 的无边框+阴影、各类 QPainter 圆角阴影 Demo）在 Qt Widgets 上的共识是：

```
backdrop → blur → tint → saturation → rim → sheen → shadow → content
```

Linux 下 Qt 没有原生 backdrop blur，因此由 `LiquidBackdrop` 维护一张**预模糊的世界背景图**
（降采样/升采样近似 box blur，仅在尺寸/主题变化时重建），`painter.sample_backdrop()` 让每个玻璃组件
按自己在窗口中的坐标采样对应区域，再叠加 tint、内高光、1px 对角渐变描边和极轻外发光。
`GlassMixin` 只负责材质层，Qt 原生类继续负责文字、图标、焦点和语义，因此切主题只需一次
`GlassThemeManager.apply()` + 重绘，无需遍历控件树。

材质在深色底上的两条硬约束（旧版踩过）：
1. 顶部内高光必须是**固定高度（≤92px）的线性渐变**——用 `max(w,h)*0.85` 的径向高光会把整块深色表面洗成浅灰；
2. 玻璃填充要低透明度（`card_fill ≈ 0.05`、`rim ≈ 0.11`），否则每张卡片都像一块发光的板子，文字反而更难读。
`GlassLabel` 一类纯文字控件**不参与玻璃绘制**，否则每个标题后面都会出现一条横向亮条。

### Qt 组件 → 玻璃组件映射

| Qt | 玻璃版本 | Qt | 玻璃版本 |
| --- | --- | --- | --- |
| QWidget | `GlassWidget` | QPushButton | `GlassButton` / `GlassPillButton` / `GlassChip` |
| QFrame | `GlassFrame` / `GlassPanel` / `GlassCard` | QToolButton | `GlassToolButton` / `GlassIconButton` |
| QGroupBox | `GlassGroupBox` | 导航按钮 | `GlassNavButton` |
| QStackedWidget | `GlassStackedWidget` | QCheckBox | `GlassCheckBox` / `GlassSwitch` |
| QScrollArea | `GlassScrollArea` | QRadioButton | `GlassRadioButton` |
| QScrollBar | `GlassScrollBar` | QLineEdit | `GlassLineEdit` / `GlassSearchBox` |
| QSplitter | `GlassSplitter` | QTextEdit / QPlainTextEdit / QTextBrowser | `GlassTextEdit` / `GlassPlainTextEdit` / `GlassTextBrowser` |
| QToolBar | `GlassToolBar` | QComboBox | `GlassComboBox` |
| QStatusBar | `GlassStatusBar` | QSpinBox / QDoubleSpinBox | `GlassSpinBox` / `GlassDoubleSpinBox` |
| QMainWindow | `GlassMainWindow` | QSlider | `GlassSlider` |
| QLabel | `GlassLabel` / `GlassBadge` | QProgressBar | `GlassProgressBar` |
| QListWidget | `GlassListWidget` | QTabBar / QTabWidget | `GlassTabBar` / `GlassTabWidget` |
| QTableWidget | `GlassTableWidget` | QMenu | `GlassMenu` |
| QTreeWidget | `GlassTreeWidget` | QDialog / QMessageBox | `GlassDialog` / `GlassMessageBox` |
| 分段控件 | `GlassSegmentedBar` | 装饰 | `GlassCube` |

组件状态：normal / hover / pressed / checked / selected / focus / disabled，均通过令牌缩放 tint、rim、glow。

## 4. 任务监控 + 日志面板（PEX Log 内嵌）

上下分区界面，液态玻璃风格，样式参数全部由一处全局配置驱动，颜色由主界面全局主题变量控制：

```
core/monitor_config.py   MonitorConfig / MonitorStyle：透明度、圆角、阴影、状态配色表、
                        DAG 行几何、字体、两个定时器间隔、日志路径（唯一配置入口）
core/task_model.py       TaskStatus / CellTask / TaskBoardModel：动态 PEX 节点、
                        DAG 跳过规则、节点级统计、过滤、外部 push_status() 推送接口
core/logtail.py          LogTailReader：按 offset 增量读取、轮转 / 截断 / 文件不存在
pages/monitor.py         UI 构建 + 两个独立 QTimer 刷新循环
```

- 上区：6 张液态玻璃统计卡（总数/等待/运行中/成功/失败/跳过，统计**全部节点**状态）+ **紧凑作业矩阵**。
  矩阵初始为空，作业只通过 `push_status()` / `push_tasks()` 注入；矩阵区与详情区在水平
  `GlassSplitter` 中按 **2:1** 分配宽度并可拖动。详情面板只保留 CELL / NODE / STATUS 三项，
  无空状态提示行；点击任一形状仍展示该作业信息，PEX 数量按行可变。
- 规则：脚本准备失败 → LVS 与全部 PEX 跳过；LVS 失败 → 全部 PEX 跳过。
- 搜索框匹配 cell 名称 / 节点名 / 节点状态文本，状态下拉筛选「任一节点状态」命中该状态的行。
- 下区：只读等宽日志窗口；顶部去掉描述文字与 Refresh 行，日志路径靠左，右侧为
  `Open Result` / `Open Log` 两个按钮（对齐 AnalogCAD pex 的 Log 页）+ 自动滚动开关。
- 定时器：`task_timer`（任务与统计刷新）与 `log_timer`（日志增量）间隔独立可配，默认 1200ms / 600ms。
- 边界：日志不存在/轮转/截断、非法状态与节点、筛选无结果均有提示；日志行数与高亮数量有上限。
- **无面板级颜色风格设置**：监控界面只嵌入当前主界面，`MonitorConfig.resolve()` 从
  `glass.theme.current_theme()`（主界面全局主题）派生全部色值；切换主界面风格即同步换色，
  不设置页面级 `APP_PROPERTY`，也不触碰 `QApplication`。调整 `CONFIG` 或调用 `set_config()`
  只改透明度、圆角、阴影、几何与定时器等参数。

## 4b. PEX 工具页与 AI 助手

- `vir/pv/pex.py`：按原版目录布局的 **PEX 单文件工具**，后端（脚本生成、批处理、配置加载、
  LVS rule 解析）与原版 UI 结构合并在一起，从 `app.py` 直接 `from vir.pv.pex import PexPage`。
  前端按 AnalogCAD `JwPexPage` **一比一复制组件类型与层级**：`QTabWidget` + `QGroupBox` +
  `QLineEdit` / `QRadioButton` / `QCheckBox` / `QPushButton` / `QScrollArea`，不替换成玻璃类。
  原生控件由 `glass.native_style.apply_native_style()` 统一主题化：卡片有底色与 1px 描边、
  输入框有边框与强调色焦点环、按钮有 hover/pressed 态，配色随窗口主题切换（其他页面的
  `QTabWidget` 原生子控件可直接复用，卡片标题仅用主题 accent 色文字、无边框无底色）。去掉顶部 PEX 标题，
  三个 tab 按文字宽度自适应；Project 与 Sch/Lay 三列对齐，Virtual Name 独占一行，
  Corner Section 每行最多 5 个复选框并自动换行，Extract Mode 为 `RC/R/C/None`，
  原版 Couple 三行已从界面移除。Start Pex 页保留原版 Load / Save / Run 按钮组。
- **Log 标签嵌入新的作业监控界面**：PEX 的日志文件与结果目录通过 `set_log_path()` /
  `set_result_dirs()` 直接流入矩阵、详情面板与日志栏，Open Result / Open Log 打开的就是本次运行产物。
- `core/ai_context.py` + `pages/chat.py`：参考 ChatGPT / Claude / Open WebUI 的成熟交互，
  实现左侧「新对话 + 搜索 + 历史对话」、自动标题、消息气泡（复制 / 固定 / 重新生成）、
  **可见的上下文预算**（系统提示 + 固定消息 + 最近 N 轮 + 压缩摘要 + token 估算），
  以及启用上下文 / 轮数 / 压缩历史 / 清空上下文控制；会话持久化到 `~/.analog_cad/conversations.json`。
  消息区与输入区之间是可拖动的竖向 `GlassSplitter`，Send 固定 `64×52`（字号不变）。
- `skills/`：下载 12 个 Anthropic 官方热门 Agent Skills（每个目录一份 `SKILL.md`，
  含 `skill-creator` / `webapp-testing` / `mcp-builder` / `frontend-design` / `canvas-design` 等），
  遵循 name/description front matter 与渐进式披露规范。

## 5. 与原版的差异

| 项目 | 原 AnalogCAD | Analog_CAD |
| --- | --- | --- |
| 标题栏 | `JwAnalogCadTitleWidget` 独立 44px 条 + 单独 `title_bar` 样式 | `GlassTitleBar` 是 `GlassShell` 内的一行，与主页面共享同一块玻璃 |
| 菜单栏 | 无 | 无（已移除，主题入口在标题栏风格按钮） |
| 主页面 | 侧栏 + QStackedWidget，标题栏在外部 VBox | 单表面：标题行 / 菜单栏 / 导航+页面 / 状态行都在一个 shell 内 |
| 窗口形状 | 16px 外边距 + 30px 大圆角 + 外发光 | 全出血直角窗口，圆角只给卡片 |
| 主题 | 7 套 QSS 主题（含 glass） | 14 套令牌主题（10 亮色渐变 + 4 深色），液态玻璃材质 + 窗口作用域 QSS |
| 设置 | `~/.Analog_CAD/setting.json` | XDG `~/.config/analog_cad/setting.json` |
| 字体 | Microsoft YaHei | `preferred_font_family()` 通过 QFontDatabase 解析已安装字体（Noto Sans CJK SC / WenQuanYi / DejaVu…），避免 Qt 因字体缺失而不绘制文字 |
| 业务 | 7 套主题 + 21 页面 + 进程清理 | 9 分组 / 20 页面、进程清理、AI/Flow 信号契约保留 |
| 平台 | 跨平台 | Linux only（`/proc`、POSIX 信号、XDG、LF、bash 启动脚本） |

原 `vir/pv/pex.py` 的 EDA 批处理逻辑已并入本文件的非 Qt 半区（bsub / cds.lib / SKILL），
`PEX` 页面不再是占位页；`GlassProcessManager` 保留关闭时清理子进程与 LSF 作业的行为。
