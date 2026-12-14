---
name: bitsassembler
description: 用 Codex 操作 Windows 上的 BitsAssembler 1.7.0 软件，启动、切换器件设计、生成或打开器件、核对软件参数、截取画布和诊断弹窗。
---

# BitsAssembler 软件入口

只处理软件、配置和设计文件。用户自行负责设备与现场事务。不生成操作规程、换件提示、人工确认清单或现场进度记录，不连接硬件或发送宏。

- **打开或查看**：调用 `bitsassembler` MCP 的 `editor_status`。需要打开时才调用 `open_editor`，需要查看时用 `editor_view`。主窗口有阻塞弹窗时停在当前界面，报告弹窗标题，不替用户关闭或选择。
- **绘图**：按[设计技能](../bitsassembler-design/SKILL.md)创建器件。[批量任务](../bitsassembler-batch/SKILL.md)先在本地准备文件，按需打开。
- **核对**：读文件用 [配置技能](../bitsassembler-profiles/SKILL.md) 的 `inspect_profiles`、`inspect_job`。实际打开已生成器件用 `reopen_job`。区分文件值和编辑器回读值。
- **异常**：按[软件诊断](../bitsassembler-diagnose/SKILL.md)处理。用户说继续时先读窗口状态，从上次的 job 继续软件任务，避免重复生成。

只报告对应的软件结果：job、实际界面状态、关键参数差异、截图或文件路径。工具缺失时查 `codex mcp get bitsassembler`。本机入口为 `D:\orca\battary\bitsassembler_bridge\server.py`。
