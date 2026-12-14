# Codex → BitsAssembler 1.7.0

## 直接使用 Skills

需要边做边提示时，告诉 Codex：`$bitsassembler 带我逐步完成作业 <job>，换东西时停下来等我。`

软件端负责设计、读取配置、提示和记录。基底装夹、换棉芯、换墨盒、清洗效果判断、实机动作和取样由你操作。每次只提示一项。回复“已完成”确认普通步骤；换件时可回复“换好了”。选择墨路按提示回复“同墨续用”“专用墨盒”或“复用墨路”。“本层完成”是本层现场结束的单独确认。

可随时回复“暂停”“异常”或“取消流程”，这些只控制协作记录。用“恢复”回到原项。换会话后说 `查询未完成的 BitsAssembler 作业` 即可。进度保存在本机 `jobs/operator.sqlite3`，不随示例包分发。只想看说明时用离线作业单。

在 Codex 新会话输入 `$bitsassembler` 加任务描述。总入口和 8 个专项技能位于 `skills/`，已安装至本机 `~/.codex/skills/`。

| 技能 | 用途 |
|---|---|
| `$bitsassembler` | 从设计到结束保存的任务入口 |
| `$bitsassembler-startup` | 软件启动、现场开机与装墨准备 |
| `$bitsassembler-clean` | 读取清洗设置，区分不同换墨情景 |
| `$bitsassembler-align` | 喷孔测试、墨滴观测、分层对齐 |
| `$bitsassembler-design` | 叉指、单网布线、多层设计，见[参数样例](skills/bitsassembler-design/references/examples.md) |
| `$bitsassembler-batch` | 参数扫描与批次样本 |
| `$bitsassembler-print` | 逐层参数预检与作业单 |
| `$bitsassembler-finish` | 收尾、保存、长期停用 |
| `$bitsassembler-diagnose` | 软件与设备提示定位 |

例如：`$bitsassembler 为 TwoLayer_9e956b248b 生成复用墨路换墨、长期停用的离线作业单，并检查每层对应的清洗设置。`

实际示例：[双层界面截图](jobs/TwoLayer_9e956b248b/BitsAssembler.png) · [换墨与长期停用作业单](jobs/TwoLayer_9e956b248b/workflow_reuse_idle_20261214_163439_585054.md)。示例用于验证软件字段，`16-Test` 是测试配置。

## 编辑器

本机 Windows 桌面使用。已在 Codex 注册 `bitsassembler` 标准输入输出 MCP 服务。新建 Codex 会话后可直接说：

> 用 bitsassembler 画 10 对叉指电极，名称 IDE10，材料 16-BASE-CP12，网格 20 µm，指长 8000 µm，指宽和间距各 200 µm，左右汇流条各宽 900 µm。打开后用 editor_view 给我看实际画布。

这是 **10 × 7.8 mm 的离线设计样例**。材料名与网格用于验证软件读写，未验证工艺和打印效果。

## 接口

| 工具 | 功能 |
| --- | --- |
| `editor_status` | 查看软件窗口及弹窗标题、器件库位置 |
| `open_editor` | 复用或启动本机 1.7.0，切换至器件设计 |
| `draw_comb` | 自动创建、载入叉指电极并回读网格 |
| `draw_rectangles` | 用多个实心矩形组合单物理层图形 |
| `reopen_job` | 用上次返回的 `job` 重新加载生成的器件 |
| `editor_view` | 读取真实软件主窗口截图 |
| `inspect_profiles` | 只读本机 `.ink` 的清洗开关、动作、喷头类型和基底文件名 |
| `plan_workflow` | 生成有手册页码的 Markdown 作业单；`change` 为 `same`、`dedicated`、`reuse` 或 `unknown`，`long_idle` 表示长期停用 |
| `operator_start` | 按 job 建立人工交接记录，已有未完成流程则续接 |
| `operator_status` | 查当前项；不提供 job 时列出未完成流程 |
| `operator_reply` | 接收当前步骤专属 token 与用户的明确回复，单步记录、暂停、恢复或取消 |
| `draw_stack` | 创建 1–6 个物理层并逐层打开属性回读 |
| `route_pads` | 连接两个焊盘，直角布线避开矩形禁布区 |
| `prepare_batch` | 每次 1–20 个设计，仅写离线文件，按需逐个重开 |
| `rebuild_job` | 用唯一匹配的完整材料名重建旧版文件，新建副本 |

`draw_rectangles` 示例参数：

```json
{
  "design": {
    "name": "PadTest",
    "material": "16-BASE-CP12",
    "pitch_um": 30,
    "rectangles": [
      {"x": 0, "y": 0, "width": 900, "height": 900},
      {"x": 900, "y": 390, "width": 3000, "height": 120},
      {"x": 3900, "y": 0, "width": 900, "height": 900}
    ]
  }
}
```

`design.py` 生成原厂 `.component` 和同名目录下的 `.layer`，几何单位从整数微米转换到毫米。`windows_ui.py` 将新器件写入 Windows 文档目录的 `Bluuprint\BitsAssembler\OtherPrintLib.pretty`（本机在 OneDrive 下），用 Win32 控件消息进入器件设计和加载窗口。物理层及属性图标通过列表内部的相对行列位置访问，逐层核对名称、工艺、材料和网格。`jobs\<job>` 留存参数、器件、黑白位图和 `BitsAssembler.png`。每次新建会追加独立名称的器件。

原厂材料下拉框可能将 `BASE-CP12` 之类的简称回退为首项。现在先匹配本地完整文件名，再回读软件层属性；旧 `job` 请用 `rebuild_job` 建校正副本。以 `inspect_profiles` 列出的名称为准。清洗开关是文件配置，现场校准、喷孔状态和实机动作未验证。

## 本机运行

保持登录同一 Windows 桌面。只打开一个 BitsAssembler 主窗口；有未保存提示时先在软件中处理。如需查验 Codex 配置，在 PowerShell 执行 `codex mcp get bitsassembler`。若当前会话未发现工具，重启 Codex。

本目录的 `runtime\bin` 来自用户提供的 MSI 解包，原厂软件还使用本机 AppData 配置和文档目录的材料库。迁移电脑时请先准备相同版本的原厂软件并打开；在本目录重新建立虚拟环境及注册：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
codex mcp add bitsassembler -- "$pwd\.venv\Scripts\python.exe" "$pwd\server.py"
```

迁移技能时将 `skills` 下各 `bitsassembler*` 文件夹复制至 `~/.codex/skills/`，按需更新本机路径。移除 Codex 注册：`codex mcp remove bitsassembler`。本工具覆盖离线设计界面和作业规划。
