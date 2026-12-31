# Blue Maya Plugins｜Maya 插件合集

按插件分目录收录，每个目录提供使用说明、一键安装包和单文件直跑版。点击插件名查看使用说明。

## 插件目录

| 插件 | 功能 | 安装版 | 直跑版 |
| --- | --- | --- | --- |
| [TopoGun Bridge 3.2](./topogun-bridge/) | Maya ↔ TopoGun 3 参考模型发送、拓扑取回及导出监测。 | [下载 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG_3_2.zip) | [下载 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG3_2.py) |
| [Blue 云台 12.0.0](./blue-workbench/) | 把常用 Maya 工具窗口组织到同一画布，保存和恢复工作布局。 | [下载 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/blue-workbench/BlueWorkbench-v12.0.0.zip) | [下载 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/blue-workbench/BlueWorkbench_v12.py) |
| [全能管家 8.3.1](./asset-guardian/) | 模型检查、备份、材质贴图、UV 清理与导出准备。 | [下载 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/asset-guardian/Blue_AssetGuardian_8.3.1.zip) | [下载 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/asset-guardian/全能管家8.3.1.py) |

**TopoGun Bridge 3.1 历史版本**　[一键安装 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG_3_1.zip) · [单文件直跑 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG3_1.py)

## 使用方法

- **临时试用**　下载 PY 文件，拖进 Maya 视口。若浏览器直接显示代码，请另存为原文件名，保留 .py 扩展名。
- **长期使用**　下载对应 ZIP，完整解压，选择工具架后把安装入口拖进视口。每个插件的入口见下表。

| 插件 | 安装入口 | 安装后能否删除解压目录 |
| --- | --- | --- |
| TopoGun Bridge | `BlueTG_Install.py` | 可以。运行文件已复制到当前 Maya 版本的用户脚本目录。 |
| Blue 云台 | `BW_Install.py` | 保留解压目录。移动后需重新定位。 |
| 全能管家 | `AG_Install.py` | 保留解压目录。移动后需重新安装。 |

TopoGun Bridge 的自动取回需要先在 TopoGun 导出网格。高密度模型建议只作参考，实测 41.9 万面模型作为可编辑网格加载时 TopoGun 曾退出。

## 开发与历史版本

[Maya 插件开发 Skill](https://github.com/bluejain/Prompt-Skills/tree/main/maya-tool-development) 规定双版本交付、安装升级及重启验收流程。历史版本保留在 [云台原仓库](https://github.com/bluejain/blue-workbench) 和 [全能管家原仓库](https://github.com/bluejain/Blue_AssetGuardian_8.3.1)。
