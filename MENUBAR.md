# 带子菜单的菜单栏怎么做：开源实现调研 + 本项目落地

> 目标：给 `Analog_CAD` 这种 PyQt5 + 无边框自绘窗口加上传统桌面软件的菜单栏（File / Edit / View / Tools / Help），并且要有二级、三级子菜单、单选式风格切换、复选框开关、快捷键。
> 本文先总结开源项目里的通行做法，再给本项目的具体代码位置。

---

## 1. 一句话结论

Qt 里"带子菜单的菜单栏"从来不是自己画的：**菜单栏是 `QMenuBar`，菜单和子菜单都是 `QMenu`，可点项是 `QAction`；子菜单 = 在 `QMenu` 上再调一次 `addMenu()`**，层级可以无限嵌套，箭头、快捷键、单选框、复选对勾全部由 Qt 负责，开发者只负责结构和样式。

```python
bar = QMenuBar(parent)                 # 或 QMainWindow.menuBar()
view = bar.addMenu("&View")            # 一级
modules = view.addMenu("Modules")      # 二级
verify = modules.addMenu("Verify & RC")# 三级
verify.addAction("PEX")                # 叶子动作
```

`QMenu::addMenu()` 的语义是"把 menu 作为子菜单挂上去，返回它的 `menuAction()`"（[Qt 6 · QMenuBar](https://doc.qt.io/qt-6/zh/qmenubar.html)）；`QMenuBar::addMenu()` 则把菜单挂到栏上，并**默认接管所有权**（`addMenu(QMenu*)` 重载不接管，需要自己保证 menu 的生命周期）。这正是"菜单显示了但一松手就崩/消失"的经典坑。

## 2. 开源项目里的几种做法

| 来源 | 做法 | 可借鉴点 |
| --- | --- | --- |
| Qt 官方 Menus 示例 | `createActions()` + `createMenus()` 两段式；`QActionGroup` 管理"左/中/右对齐"单选 | **动作与结构分离**；互斥项用 `QActionGroup`，不要手写 checked 逻辑 |
| [Real Python: Menus, Toolbars, Status Bars](https://realpython.com/python-menus-toolbars/) | `editMenu.addMenu("Find and Replace")` 建子菜单；`QMenu.clear()` + `addActions()` 动态重建 "Open Recent" | 动态子菜单（最近文件、最近设计）用"清空再填" |
| [ZetCode PyQt5 menus](https://zetcode.com/gui/pyqt5/menustoolbars/) | `fileMenu.addMenu(QMenu('Import'))`；macOS 上 `menubar.setNativeMenuBar(False)` | 想自己控样式就必须关掉原生菜单栏，否则 QSS 无效 |
| [qute: menuFromDictionary](https://pypi.org/project/qute/) | `{'Label': fn}` / `{'Label': dict}` / `{'Label': None}` 递归生成 QMenu | **数据驱动**：菜单结构写成 dict，递归建树；`None` 即分隔符 |
| [learndataanalysis 递归菜单](https://learndataanalysis.org/how-to-attach-menu-items-to-a-push-button-pyqt5-tutorial/) | `add_menu(data, menu)` 判断 dict/list/str 递归 | 同上，20 多行就能把任意嵌套数据变成菜单 |
| [pyqt-custom-titlebar-window](https://pypi.org/project/pyqt-custom-titlebar-window/) | 可以把 **QMenuBar 当成标题栏**用：拖动菜单栏移动窗口、双击最大化，右上角自动放 min/max/close | 无边框窗口里菜单栏兼作拖动区 |
| [QFluentWidgets / FluentWindow](https://qfluentwidgets.com/pages/components/fluentwindow/) | 自绘标题栏 + 在标题栏里插入工具按钮；菜单类控件全部走统一主题引擎 | 标题栏按钮与菜单共用一套令牌 |
| [PyQt-Frameless-Window](https://pyqt-frameless-window.readthedocs.io/en/latest/usage.html) | `FramelessWindow` + 自定义 `TitleBar`，窗口拖动/缩放交给库 | 无边框窗口只做一次，别在每个控件里重写 |
| [NetSentinel ui/header.py](http://raw.githubusercontent.com/ossianericson/netsentinel/main/ui/header.py) | 头部 `QMenu` 用 QSS 只设 `background/color/border/padding` 和 `::item:selected` | 弹层样式要**实色**，别指望透明+模糊 |

## 3. 六个关键点

### 3.1 层级：靠 `addMenu` 递归，不要手工画箭头

只要有子菜单，Qt 自动在右侧画箭头；箭头用 `QMenu::right-arrow` 子控件（`left-arrow` 对应 RTL），见 [Qt Style Sheets Reference](https://doc.qt.io/qt-6/stylesheet-reference.html)。所以**不要在文字里拼 "›" 或 "→"**，否则会变成双箭头，也无法跟随主题。

### 3.2 `&` 是助记符，不是普通字符

菜单标题里的 `&F` 会让 Alt+F 打开该菜单；要显示真正的 `&` 必须写 `&&`（[QMenuBar 文档](https://doc.qt.io/qt-6/zh/qmenubar.html)）。这条同样适用于**子菜单标题**——本项目 `Verify & RC` 一开始在二级菜单里被渲染成 `Verify _RC`（`&R` 被吃掉当快捷键），改成 `title.replace("&", "&&")` 才正确。

### 3.3 单选与复选

- 风格/视图这类互斥项：`QActionGroup` 且 `setExclusive(True)`，每个 action `setCheckable(True)`；
- 独立开关（导航栏显隐、动画开关）：`setCheckable(True)` 即可，勾选标记由 `QMenu::indicator:checked` 画。

### 3.4 无边框窗口里的菜单栏

本项目主窗口是 `QWidget` + `FramelessWindowHint`，不是 `QMainWindow`，所以：

1. 直接 `GlassMenuBar(QWidget)` 放进布局，不依赖 `QMainWindow.menuBar()`；
2. 必须 `setNativeMenuBar(False)`，否则 macOS 会把菜单搬到系统菜单栏、QSS 失效；
3. `QMenuBar` 自己会画一条底部边线/背景，用 QSS 把 `background: transparent; border: none;` 清掉，再在自己的 `paintEvent` 里补一条 1px 发丝线；
4. 弹层（`QMenu`）不能透明：QSS 只支持纯色，想要"玻璃弹层"要么接受接近不透明的实色，要么自己用 `QWidget` + `Qt.Popup` 重写（成本高）。

### 3.5 QSS 要写的子控件

| 选择器 | 作用 |
| --- | --- |
| `QMenuBar::item` / `:selected` | 一级菜单文字、悬停底色 |
| `QMenu::item` / `:selected` / `:disabled` | 菜单项、高亮、禁用 |
| `QMenu::indicator` / `:checked` | 复选/单选的小方块 |
| `QMenu::separator` | 分隔线 |
| `QMenu::right-arrow` | 子菜单箭头（可换图标或隐藏） |
| `QMenu` 本体 | 背景、边框、圆角、内边距 |

### 3.6 数据驱动：菜单从工作区定义生成

本项目有 9 个分组 / 19 个页面（`core/workspace.py`），手写 action 不现实，所以 View → Modules 是**遍历 `SECTIONS` 与 `pages_for_section()` 生成的三级菜单**；分组标题来自数据，页面标题来自数据，点击后统一走 `show_page(key)`。新增页面时菜单自动多一项，不需要改菜单代码。

## 4. 本项目的实现

### 4.1 组件：`glass/widgets.py`

```python
class GlassMenuBar(GlassMixin, QMenuBar):
    """无边框窗口里的菜单栏：透明底 + 底部 1px 发丝线。"""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setNativeMenuBar(False)      # macOS 也走自绘
        self.setFixedHeight(30)           # 与标题栏同一节奏，不再是系统 22px
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
```

`QMenu` 侧统一用 `GlassMenu`（`Qt.Popup` + 实色 `popup_fill`），保证弹层不透明、不被窗口合成器吃掉。

### 4.2 结构：`_build_menubar()`（原 `app/window.py`，现窗口代码已合并至根 `app.py`；菜单栏后续已移除，此处保留设计记录）

```
File    New design ▸ (Schematic / Layout / Analysis flow)
        Open recent ▸ (3 designs)
        ─────
        Import ▸ (Design files / Packages · PDK)
        Export ▸ (GDSII / OpenAccess / Verilog)
        ─────
        Quit                                  Ctrl+Q
Edit    Find module                           Ctrl+K
        ─────
        Expand all groups / Collapse all groups
View    Modules ▸ 9 个分组 ▸ 各自页面        ← 三级
        Interface style ▸ Graphite / Violet / Aqua   （QActionGroup 单选）
        ─────
        ☑ Navigation rail   ☑ Animated backdrop
Tools   PEX extraction / Flow monitor / Simulation runs / Signoff / Regression
        ─────
        Clear finished jobs
Help    Keyboard shortcuts / Documentation
        ─────
        About Analog_CAD
```

要点：
- 全部用 `GlassMenu` 建，父子关系明确（父 menu 持有子 menu），生命周期跟着窗口走；
- `_act(menu, text, slot, shortcut=None, checkable=False, checked=False)` 一个 helper 包掉 `QAction` 创建、`triggered` 连接、`addAction`；
- 主题切换的两处入口（标题栏单按钮 + View 菜单）共用 `apply_theme(name)`，并通过 `self._theme_actions` 同步勾选状态。

### 4.3 样式：`glass/theme.py`

菜单栏不再"隐形"（旧版文字用 `text_muted`，在深色底上几乎看不见）：

```
QMenuBar { background: transparent; border: none; padding: 0 8px; }
QMenuBar::item { color: #E8EDF4; padding: 4px 10px; margin: 3px 1px; border-radius: 6px; }
QMenuBar::item:selected { background: rgba(255,255,255,.10); }
QMenu        { background: <不透明深色>; border: 1px solid <rim>; border-radius: 8px; padding: 5px; }
QMenu::item  { padding: 6px 28px 6px 26px; }
QMenu::item:selected { background: rgba(90,167,255,.18); }
QMenu::indicator:checked { background: <accent>; border-radius: 2px; }   /* 8×8 方块 */
QMenu::separator { height: 1px; background: <rim_soft>; margin: 5px 8px; }
```

## 5. 踩过的坑（改代码前先看这里）

1. **Help 菜单不显示**：`bar.addMenu(help_menu)` 漏写——`GlassMenu(...)` 只是构造，不 `addMenu` 就不会上栏。
2. **`Verify & RC` 变成 `Verify _RC`**：子菜单标题里的 `&` 需要 `&&` 转义。
3. **QSS 的 `*{color:...}` 会盖住 `QPainter` 设的 palette**：自绘按钮如果只改 `opt.palette`，文字仍按 QSS 颜色画；要么在 QSS 里给该控件补 `color`，要么直接在 `paintEvent` 里 `drawText`。
4. **菜单栏高度**：`setFixedHeight(30)` 后要把 `QMenuBar` 的 `padding` 算进去，否则首项会贴左边缘。
5. **无边框窗口拖动**：菜单栏区域默认不参与拖动；如需"拖菜单栏移动窗口"，在 `mousePressEvent` 里转发到窗口的 `startSystemMove()`。

## 6. 参考

- Qt 6 · QMenuBar（`addMenu` 三个重载、`&` 助记符、`&&` 转义）：<https://doc.qt.io/qt-6/zh/qmenubar.html>
- Qt 6 · QMenu（`addMenu` 作为子菜单、`addSection`）：<https://doc.qt.io/qt-6/qmenu.html>
- Qt Style Sheets Reference（`QMenu::item / indicator / right-arrow / separator`、`QMenuBar::item`）：<https://doc.qt.io/qt-6/stylesheet-reference.html>
- Qt Menus Example（`QActionGroup` 单选范式）：<https://doc.qt.io/qt-6/qtwidgets-mainwindows-menus-example.html>
- Real Python · Menus, Toolbars, Status Bars：<https://realpython.com/python-menus-toolbars/>
- ZetCode · PyQt5 menus and toolbars：<https://zetcode.com/gui/pyqt5/menustoolbars/>
- qute · `menuFromDictionary`（dict → 菜单递归）：<https://pypi.org/project/qute/>
- pyqt-custom-titlebar-window（菜单栏当标题栏）：<https://pypi.org/project/pyqt-custom-titlebar-window/>
- QFluentWidgets · FluentWindow（自绘标题栏 + 统一主题）：<https://qfluentwidgets.com/pages/components/fluentwindow/>
- PyQt-Frameless-Window · Usage：<https://pyqt-frameless-window.readthedocs.io/en/latest/usage.html>