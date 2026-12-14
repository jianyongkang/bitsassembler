# Codex 控制 BitsAssembler 1.7.0

只处理 Windows 原厂软件、器件文件和配置。新建 Codex 会话后可直接输入：

> $bitsassembler 核对 TwoLayer_9e956b248b 的器件索引、图层与材料配置，不切换窗口。

> $bitsassembler 在编辑器里创建 10 对叉指电极，名称 IDE10，材料 16-BASE-CP12，网格 20 μm，指长 8000 μm，指宽和间距各 200 μm，汇流条宽 900 μm。回读图层并截图。

## 5 个 Skills，12 个 MCP 工具

| 技能 | 软件功能 | 工具 |
|---|---|---|
| `$bitsassembler` | 启动、切换器件设计、窗口状态和截图 | `open_editor`、`editor_status`、`editor_view` |
| `$bitsassembler-design` | 叉指电极、矩形组合、单网直角布线和多层器件 | `draw_comb`、`draw_rectangles`、`route_pads`、`draw_stack` |
| `$bitsassembler-batch` | 批量生成文件，按编号载入 | `prepare_batch`、`reopen_job` |
| `$bitsassembler-profiles` | 只读比对配置、设计和库副本 | `inspect_profiles`、`inspect_job` |
| `$bitsassembler-diagnose` | 软件弹窗和加载错误，重建旧版器件副本 | `editor_status`、`inspect_job`、`rebuild_job` |

[绘图参数示例](skills/bitsassembler-design/references/examples.md) · [双层器件截图](jobs/TwoLayer_9e956b248b/BitsAssembler.png)

`jobs/<job>` 保存设计 JSON、原厂 `.component`、同名目录下的 `.layer` 和位图。按需载入时会追加至 Windows 文档目录下的 `Bluuprint\BitsAssembler\OtherPrintLib.pretty`，并在编辑器内逐层核对名称、材料、工艺和网格。`inspect_job` 只读磁盘；`reopen_job` 才会切换编辑器。遇到未识别弹窗或用户已修改库副本时停止，保留现有内容。

## 安装与迁移

本机已注册 `bitsassembler`。若 Codex 仍显示旧工具，重启 Codex。用 `codex mcp get bitsassembler` 查看路径。迁移时先打开原厂 BitsAssembler 1.7.0，在本目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
codex mcp add bitsassembler -- "$pwd\.venv\Scripts\python.exe" "$pwd\server.py"
```

把 `skills/` 下的五个目录复制到 `~/.codex/skills/`。分发包不含原厂软件，自动启动依赖本机 `runtime/bin/BitsAssembler.exe`。
