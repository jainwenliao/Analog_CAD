# 液态玻璃组件开源实现调研

> 面向 Analog_CAD 的 PyQt5 / Linux 重构，记录"开源项目里液态玻璃（Liquid Glass / Glassmorphism）组件是怎么做出来的"以及本项目的落地方式。

## 1. 调研到的开源项目 / 资料

| 项目 / 资料 | 技术栈 | 关键做法 |
| --- | --- | --- |
| [pyqt-liquidglass](https://pyqt-liquidglass.readthedocs.io/)（helpers / examples） | PyQt/PySide + macOS AppKit | `WA_TranslucentBackground`、`WA_NoSystemBackground`、`window()->winId()` → NSWindow，设置 full-size content view / transparent titlebar；控件样式用 `rgba(255,255,255,0.15)`、`border-radius: 8px`、hover/pressed 的 alpha 变化 |
| [zhiyiYo/PyQt-Frameless-Window](https://github.com/zhiyiYo/PyQt-Frameless-Window) | PyQt5，跨平台（Linux 需 xcffib） | 无边框窗口 + 移动/拉伸 + 窗口阴影 + Win10 acrylic / Win11 mica / macOS blur；说明"毛玻璃依赖平台合成器"，Linux 上没有现成 backdrop blur |
| [zhiyiYo/QFluentWidgets](https://github.com/zhiyiYo/QFluentWidgets) | PyQt/PySide Fluent Design | Acrylic brush / 亚克力材质：半透明色层 + 背景采样模糊 + 细边框；主题引擎统一令牌、按伪态切换 |
| [PyQt5/PyQt - FramelessDialog.py](https://github.com/PyQt5/PyQt/blob/master/Demo/FramelessDialog.py)（[中文解析](https://www.pyqt5.com/archives/shadowradius)） | PyQt5 | `WA_TranslucentBackground` + `QGraphicsDropShadowEffect` + `paintEvent` 里 `drawRoundedRect`，做圆角阴影窗口 |
| [Xuangeaha/wish3 - RoundShadow.py](http://github.org/Xuangeaha/wish3/blob/main/RoundShadow.py) | PyQt5 | 50 行演示：`QGraphicsDropShadowEffect(blurRadius=20, offset=0)` + `QPainter.Antialiasing` + `drawRoundedRect`，外层透明、内层着色 |
| [izynu/ochrelle - glassmorphism style guide](https://github.com/izynu/ochrelle/blob/main/skills/ochrelle-glassmorphism/references/style-guide.md) | CSS 设计规范 | 给出精确配方：`.glass-sheet/card/modal` 三级材质、`backdrop-filter: blur(12/16/20px) saturate(150/160/180%)`、`1px --glass-border`、`inset 0 1px 0 --glass-sheen`、`0 8px 24px ...` 阴影、8px 网格、14–20px 卡片圆角、24–28px 模态圆角、`@supports not` 降级块 |
| [thanhtupppp/ui-morphism-design-skills - glassmorphism](https://github.com/thanhtupppp/ui-morphism-design-skills/blob/main/skills/glassmorphism/SKILL.md) | 设计规范 | 明确材质栈 `backdrop → blur → tint → saturation → rim → shadow → content`；"blur 属于材质层，绝不模糊文字/图标"；状态层级、可访问性、性能规则（只模糊小的有界表面、避免嵌套 backdrop 采样） |
| glassmorphism 原理文章（[E7WAY](https://e7way.com.tw/article-info.asp?id=187)、[whoops.tw](https://whoops.tw/figma-glassmorphism-meaning)） | 设计原理 | 四个缺一不可的条件：半透明、背景模糊、1px 细边框与内光、层次与阴影；强调"背景依赖"——先做丰富背景，再长玻璃 |
| PyQt 图形效果文章（QGraphicsEffect / Colorize / Blur / DropShadow） | PyQt5 | `QGraphicsBlurEffect` 只能模糊控件自身内容，不能模糊其背后的窗口；`QGraphicsColorizeEffect` 可做主题调色，多个 effect 有渲染顺序问题 |

## 2. 提炼出的实现要点

1. **材质是一组条件的叠加，不是一个属性**：半透明 tint + 背景模糊 + 1px 高光描边 + 顶部内高光 + 柔和外阴影/光晕 + 高对比前景文字。
2. **背景强耦合**：背景必须有渐变、光斑、流动光带等变化，玻璃才"看得见"；纯色背景上玻璃几乎不可见。
3. **分层（tier）**：sheet(12px) / card(16px) / modal(20px) 三级透明度、模糊与阴影递增；避免玻璃套玻璃套玻璃。
4. **主题令牌化**：颜色、圆角、间距、模糊半径、饱和度、字体全部是语义 token，切主题只换令牌，不遍历控件树。
5. **状态机**：normal / hover / pressed / checked / selected / focus / disabled，用 alpha 与 rim 强度表达，而不是换一张图。
6. **Qt Widgets 上的现实约束**：
   - `WA_TranslucentBackground` + `FramelessWindowHint` 是无边框玻璃窗口的前提；
   - `QGraphicsBlurEffect` 模糊的是控件自身，**不是**背后的内容，Linux 上也没有系统级 acrylic/mica/vibrancy；
   - 因此要么用平台合成器（Windows DWM / macOS NSVisualEffectView / Wayland blur 协议），要么**自己维护一张背景快照并模糊**，让每个玻璃控件按坐标采样；
   - 复杂控件（QSlider / QProgressBar / QTabBar / QScrollBar / QCheckBox）原生 style 会画自己的 groove/bevel，必须重写 `paintEvent` 用 `QPainter` 自绘，或让 QSS 把背景/边框设透明后仅保留 `style().drawControl(CE_*Label)` 画文字图标；
   - `QPainter.Antialiasing` + `QPainterPath.addRoundedRect` + `Q(Linear|Radial)Gradient` 是画质关键；阴影用多层描边比 `QGraphicsDropShadowEffect` 更可控（且不会有 effect 叠加顺序问题）。

## 3. 在 Analog_CAD 中的落地

| 调研结论 | 本项目实现 |
| --- | --- |
| 材质栈 | `glass/painter.py: draw_glass()` 依次执行 阴影/外发光 → `sample_backdrop()` 模糊采样 → tint 线性渐变 → 内部折射径向高光 → 底部内阴影 → 对角渐变 1px rim → 顶部 sheen 线 → 焦点环 |
| 背景依赖 | `glass/background.py: LiquidBackdrop` 用 QPainter 画渐变天空、bokeh 光斑、棕榈羽叶剪影、星点、多层正弦光带（QTimer 动画），并提供 `_world` 与预模糊 `_blurred` 两张缓存图 |
| Linux 无 backdrop-filter | `sample_backdrop()` 读取 `QApplication.property("analog_cad_backdrop")`，按 `widget.mapTo(window, QPoint(0,0))` 取对应矩形，`drawPixmap` 到裁剪后的圆角路径；模糊图由降采样/升采样近似 box blur，只在尺寸/主题变化时重建 |
| 三级材质 | `GlassTheme.sheet_fill / card_fill / modal_fill` + `GlassMixin.glass_tier` |
| 主题令牌 | `glass/theme.py` 三套 `GlassTheme`（graphite / violet / aqua，统一"中性深色画布 + 单一强调色"），约 60 个 token；`GlassThemeManager.apply()` 推 QSS + 通知 backdrop，组件在 paint 时惰性读取 `current_theme()` |
| 组件全覆盖 | `glass/widgets.py` 为每个用到的 Qt 组件提供 `Glass*` 对应类；交互控件按"仅画标签"或完全自绘两种策略处理 |
| 状态机 | `GlassMixin._glass_state()` + `_STATE` 表缩放 tint / rim / glow |
| 无边框与阴影 | 主窗口 `FramelessWindowHint | WA_TranslucentBackground`，外边距 0、shell 半径 0（直角全出血）；窗口级外发光已移除，只保留卡片级极轻 glow |
| 菜单栏 | `GlassMenuBar` + `GlassMenu` 三级嵌套；调研与坑见 `MENUBAR.md` |
| 图标 | `core/icons.py` 在加载时把 SVG 里烘焙的品牌色（含金色 emoji）统一改写为当前主题色，一套图标跟随三套主题 |
| 性能 | 背景与模糊图缓存，动画只重绘光带；`--no-animation` 与设置页开关可关闭；模糊半径/强度可调 |

## 4. 参考图的风格拆解（已按"去金色 + 提高清晰度"改写）

原三张参考图都是亮背景 + 大圆角 + 外发光的"展示态"设计，直接搬到 1440×900 的工程界面上会压制信息层级。
现在的做法是**保留组件清单与材质语言，重做配色与几何**：

- 组件保留：主/次胶囊按钮（带尾部箭头）、4 个圆形图标按钮、状态卡（4 个指标）、分段标签、进度条、最近项目卡、CTA 卡（大标题 + 按钮 + 3D 玻璃立方体）、细边框卡片与 1px 顶部内高光。
- 配色改写：画布统一中性深色（graphite 为基准），文字 `#E8EDF4` 级、`text_muted` 0.76、`text_dim` 0.50；每套主题只有一个强调色，语义色只出现在状态处；**amber 琥珀金整套删除**（金色在深底上抢状态色、压对比）。
- 几何改写：窗口直角全出血（外边距 0、shell 半径 0），圆角只给卡片（8–10px）与胶囊控件；导航行高 30px、菜单栏 30px，信息密度按桌面软件而非展示页。
- 图标改写：原稿的彩色 emoji/SVG 图标（金星星、彩色徽章）在加载时单色化，避免"彩色噪声压过强调色"。
- 背景：抽象流体光带 + bokeh 光斑，全部 QPainter 程序化生成，不依赖图片资源。
