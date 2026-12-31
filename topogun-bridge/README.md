# Blue TopoGun Bridge 3.2 · Maya 2024.2 Windows

[返回合集](../) · **3.2 当前版本**　[一键安装 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG_3_2.zip) · [单文件直跑 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG3_2.py)

**TopoGun Bridge 3.1 历史版本**　[一键安装 ZIP](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG_3_1.zip) · [单文件直跑 PY](https://raw.githubusercontent.com/bluejain/Maya-Plugins/main/topogun-bridge/BlueTG3_1.py)

## 3.2 更新

发送前自动还原最小化的 TopoGun 窗口，文件菜单未展开时最多尝试三次，支持常见中英文文件窗口标题。

## 安装与使用

1. 完整解压 ZIP，保持 BlueTG_Install.py 与 runtime 文件夹相邻。首次安装先选择想放按钮的工具架。请先结束旧版的传输和监测。
2. 只把 BlueTG_Install.py 拖到 Maya 三维视口。Maya 如显示脚本安全提示，请核对来源。安装完成后自动打开中文面板并保存带 TG 字样的立方体按钮。
3. 确认出现按钮后，可删除 ZIP 和整份解压目录。重启同一版本、相同用户配置的 Maya，切回原工具架点击 TG。无需把脚本加入启动项。

程序保存在 Maya 返回的 userScriptDir 下的 BlueTGBridge/runtime。不要删除该运行目录，也不要把个人文件放入其中。重复拖入更新程序，沿用设置。工具架命令使用 Maya 内置图标和用户目录。不同版本或语言的独立偏好目录需分别安装。

① 发送所选多边形作参考。② 完成拓扑后取回当前可编辑网格。③ 发送并监测导出，需在 TopoGun 导出到复制的 retopo.obj 路径才触发。仍可点②直接发起导出。返回放在独立 TG_RET_ 组，Ctrl+Z 可撤销。高密度模型请仅作为参考，V3 测试中 41.9 万面模型作为可编辑网格载入曾令 TopoGun 退出。

安装实测使用独立 Maya 2024.2 中文图形实例，调用 Maya 自带 executeDroppedPythonFile 入口连续安装两次，移走测试解压目录后重启，执行保存的工具架命令，确认仅一个按钮、面板可见、两个场景回调。测试路径含中文和空格。未模拟鼠标物理拖动。

## V3.2 参考发送修复

覆盖安装时先停止监测，等待正在进行的传输结束，再拖入 BlueTG_Install.py。沿用原工具架按钮和路径设置。请确认面板底部显示 v3.2。试用直跑版时直接拖入独立文件 BlueTG3_2.py。

- 会先恢复选中的最小化 TopoGun 窗口。多个窗口时核对进程号，只操作自己的目标工程。
- 文件菜单按就绪状态等待，未展开最多尝试三次。只调用一次目标菜单项，避免重复加载。
- 识别指定进程中新出现的常见中英文文件窗口，核对窗口归属和文件名控件。不会代点保存确认、许可、恢复或未知弹窗。仅在场景树确认参考名称后报告发送成功。
- 若提示文件窗口未出现，先处理 TopoGun 弹窗。取回前请确认当前选中的是可编辑网格。若已有目标参考，请勿重复发送。必要时复制参考路径手动加载。
