---
name: bitsassembler-diagnose
description: 排查 Codex 与 BitsAssembler MCP、器件加载、材料错选、网格回读、打印前提示、清洗或喷孔异常。区分软件、文件、设备和现场问题。
---

# 故障定位

拿到原文、job 和触发步骤，先用 `editor_status`。`editor_view` 只抓主窗口，不保证显示独立弹框。按以下路径给最小恢复动作及判断依据。

| 现象 | 先检查 | 恢复边界 |
|---|---|---|
| 找不到工具 | `codex mcp get bitsassembler`，项目 `D:\orca\battary\bitsassembler_bridge` 的 `.venv\Scripts\python.exe`、`server.py` 是否存在 | 新会话重载；无需装驱动 |
| 无窗口/存在多个窗口 | 本地 Windows 已登录、版本 1.7.0、同一桌面、可见主窗口 | `open_editor`；遇到初始化、授权或未保存弹框请用户处理 |
| 找不到器件 | 完整 job 和 `jobs\<job>\design.json`、同名 `.component` 及同名图层目录；`editor_status.library` | 只重开已有 job，库与副本不同不覆盖 |
| 材料不是预期 | 对比 `inspect_profiles`、`layers_readback` 与 `design.json`。旧简称 `BASE-CP12` 曾使软件下拉框选到第一项 | 唯一匹配时可 `rebuild_job` 建副本；歧义先确认，不自动改喷头 |
| 图层/网格失败 | 检查原厂层面板宽度、高度、层顺序、材料、单位。关闭明确可取消的提示后，恢复默认布局重开 | 不用坐标盲点；报告得到的值与预期值 |
| Unconnected / 未连接 | 用户只使用离线设计时这是正常状态 | 不点连接来消除消息 |
| 门、运动、加热、推杆、超时、无应答 | 保留原始提示和最后完成层，参见 V9.9 第 99–100 页 | 停止自动重试，交现场人员核实 |
| 缺波形、缺墨水、缺基底参数 | 检查完整文件名、波形存在、喷头类型和基底厚度 | 不能靠更名伪造材料匹配 |
| 喷孔不良 | 对照第 47–54、101 页，核查气泡、墨水、棉芯和喷孔测试记录 | 持续缺孔不要无限清洗；切换到清洗和校准流程 |

输出“确定事实 / 未知项 / 下一步 / 何时停止”。不要根据离线提示推断硬件已故障。
