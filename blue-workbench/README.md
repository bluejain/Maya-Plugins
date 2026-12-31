# Blue 云台 12.0.0 · 本地试用版

[返回合集](../) · [一键安装 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/blue-workbench/BlueWorkbench-v12.0.0.zip) · [单文件直跑 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/blue-workbench/BlueWorkbench_v12.py)

安装入口为 `BW_Install.py`。直跑版下载后直接拖入 Maya 视口，无需安装。

## 两种启动方法

- **直接试用**　把压缩包里的 `standalone/BlueWorkbench_v12.py` 拖入 Maya 视口，或在脚本编辑器的 Python 页执行整个文件。内置矢量图标，无需安装。首次直跑不会改工具架。
- **长期安装**　先解压，把整个 `BlueWorkbench` 文件夹放在固定目录。选好 Maya 工具架页签，将 `BW_Install.py` 拖进视口。会启动云台并在当前页签创建按钮，清理能识别的旧云台按钮。保留同级的 `blue_workbench` 和 `icons` 文件夹。

更新时可重新拖入安装入口。工具架按钮右键里的 **Reload Blue Workbench** 会从磁盘重读模块，迁移当前卡片。**Locate Blue Workbench...** 可重新选择含 `BW_Install.py` 的目录，原目录找不到时也会提示重选。若只有单文件版，可用云台的「更多 → 添加到 Maya 工具架」建立简单启动按钮。需要右键重载和重新定位时请用完整包安装。

## 在云台里操作

| 操作 | 效果 |
| --- | --- |
| A | 打开跨页搜索，输入工具名、分组或页签名。上下键选择，Enter 定位 |
| 鼠标停在工具上按 F | 直接聚焦，不用先点卡片。没有工具时显示提示 |
| 连续按 F | 按 A 列表的顺序循环，跳过分组，原生窗口排最后 |
| Esc / Shift + F | 返回聚焦前视图 / 全览当前页 |
| 双击顶部空白、品牌文字、窗口标题栏或画布空白 | 收为悬浮钮。切到其他应用或最小化 Maya 时隐藏，回到 Maya 后单击恢复 |
| 全捕获 | 批量收进已打开的独立脚本窗口。窗口窄时可从「捕获」菜单选择 |
| F1 或顶部问号 | 打开内置使用帮助 |

浮动时聚焦单个工具会贴合界面大小。停靠左右侧栏时只改变画布视图。输入文字时保留键盘输入。双击插件卡片标题仍用于折叠，双击页签仍用于改名。

脚本编辑器、UV 编辑器等原生窗口需在「捕获 → Maya 原生窗口」中点选。部分停靠面板使用关联卡片。独立绘制的 OpenGL、WebEngine 等特殊界面可能无法嵌入。

## 打开预设时自动启动工具

1. 从插件库启动的 .py / .mel 会记录文件路径。手动捕获的窗口可右键卡片标题选「关联启动脚本…」，或在保存时集中选择启动文件。
2. 打开「插件库 → 保存布局为…」保存预设。旧预设缺少路径时，先打开工具并关联一次，再覆盖保存。
3. 下次选「插件库 → 恢复预设 · 自动启动」或「恢复上次布局 · 自动启动」。云台先复用已有窗口，再运行缺失工具的关联脚本，同一文件只执行一次。只打开云台不会执行预设脚本。
4. 只选择信任的文件。文件执行时应能直接打开对应界面。只有函数定义的模块需要关联调用其界面入口的启动脚本。文件移动、工具改名、窗口创建过慢或未关联时，可从「待恢复」查看，再手动捕获并重新保存。

预设记录布局、位置和启动路径，不保存工具内部参数或 Maya 场景。配置沿用 Maya 用户目录下的 `BlueWorkbench/workspace.json`。若要保留旧版工作区快照，可在试用前复制该文件。

## 源码与构建

功能模块在 `blue_workbench/`。入口与重载在 `__init__.py`，主窗与停靠在 `window.py`，定位及帮助在 `locator.py`，预设与脚本启动在 `library.py`，窗口捕获在 `capture.py`，悬浮钮在 `floating.py`，画布及卡片在 `canvas.py`、`cards.py`，Qt 兼容与图标在 `common.py`。

在[原始源码目录](https://github.com/bluejain/blue-workbench)运行 `python tools/build_standalone.py ../standalone/BlueWorkbench_v12.py` 可重新生成单文件版。构建会检查中文转义前后的代码结构，避免工具架存储编码改变中文文案。

## Codex Skill

[玛雅工具开发 Skill](https://github.com/bluejain/Prompt-Skills/tree/main/maya-tool-development) 总结模块拆分、工具架热重载、窗口捕获、预设恢复和 Maya 验证流程。

