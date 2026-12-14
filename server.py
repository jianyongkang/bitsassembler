"""Codex stdio tools for the local BitsAssembler v1.7.0 design editor."""
from io import BytesIO
from threading import Lock

from mcp.server.fastmcp import FastMCP, Image

from design import Design, Rect, Stack, comb, create, read_job
from routing import route
from workflow import Change, normalize, profiles, run_sheet
import operator_flow
import windows_ui as ui


mcp = FastMCP("BitsAssembler", instructions="离线器件设计，单位微米。人工协作每次只提示当前项，等用户明确回复后才调用 operator_reply。")
desktop = Lock()


@mcp.tool()
def editor_status() -> dict:
    """读取 BitsAssembler 窗口、弹窗标题与器件库路径，不启动应用。"""
    return ui.status()


@mcp.tool()
def open_editor() -> dict:
    """启动或复用 BitsAssembler 1.7.0，切换到器件设计。"""
    with desktop:
        ui.select_design()
        return ui.status()


@mcp.tool()
def draw_comb(name: str, material: str, pitch_um: int, pairs: int, finger_um: int,
              width_um: int, gap_um: int, bus_um: int) -> dict:
    """在真实编辑器创建并打开叉指电极。name 用英文字母开头的英文、数字、下划线或连字符。
    pairs 是指对数；finger_um 为单指长度；width_um 指宽；gap_um 同时为指间距和端部间隙；
    bus_um 左右汇流条宽；pitch_um 是图层网格。尺寸须为网格的整数倍。材料为原厂库名称。
    返回实际窗口标题、网格回读值、截图路径和可重新打开的 job。
    """
    design = comb(name, material, pitch_um, pairs, finger_um, width_um, gap_um, bus_um)
    with desktop:
        return ui.draw(design)


@mcp.tool()
def draw_rectangles(design: Design) -> dict:
    """创建并打开单层自定义图形。rectangles 为实心矩形列表，各项 x,y,width,height
    是整数微米，向右、向下递增。图形包围框从 (0,0) 起，所有数值对齐 pitch_um。
    材料 material 用原厂库名称。可组合焊盘、线宽测试图和蛇形线等。
    """
    with desktop:
        return ui.draw(design)


@mcp.tool()
def inspect_profiles() -> dict:
    """只读本机墨水、喷头类型、清洗开关、动作顺序与基底文件名。配置不代表实际装机状态。"""
    return profiles()


@mcp.tool()
def plan_workflow(job: str, change: Change = "unknown", long_idle: bool = False) -> dict:
    """为已有 job 生成开机、清洗、校准、逐层核对、收尾作业单。same 同墨、dedicated 专用墨盒、
    reuse 复用原墨路换墨，unknown 待确认。只生成文件，不执行机器动作。"""
    return run_sheet(job, change, long_idle)


@mcp.tool()
def operator_start(job: str, long_idle: bool = False) -> dict:
    """开始逐项人工协作。已有未完成流程则返回当前项，不重置。只记进度，不操作设备。"""
    return operator_flow.begin(job, long_idle)


@mcp.tool()
def operator_status(job: str | None = None) -> dict:
    """查询上次停在哪一步，不推进。不填 job 时列出未结束的协作流程。"""
    return operator_flow.progress(job)


@mcp.tool()
def operator_reply(job: str, token: str, reply: str) -> dict:
    """仅在用户明确回复本次提示后，原样提交该回复及当前 token。一次只处理一项。
    不代替用户确认。暂停、异常、取消流程只影响记录，不能停止设备。"""
    return operator_flow.reply(job, token, reply)


@mcp.tool()
def draw_stack(design: Stack) -> dict:
    """创建 1–6 层喷墨器件，顺序按 layers 列表。统一左上角原点，整数微米。逐层核对名称、工艺、材料和网格。"""
    with desktop:
        return ui.draw(design)


@mcp.tool()
def route_pads(name: str, material: str, pitch_um: int, start: Rect, end: Rect,
               width_um: int, clearance_um: int, keepouts: list[Rect]) -> dict:
    """单层两焊盘自动直角布线，避开矩形禁布区和间隙。焊盘总包围框从 (0,0) 起，整数微米。
    没有禁布区传 []。只画两个焊盘与走线，不画禁布区。"""
    design = route(name, material, pitch_um, start, end, width_um, clearance_um, keepouts)
    with desktop:
        return ui.draw(design)


@mcp.tool()
def prepare_batch(designs: list[Stack]) -> dict:
    """批量准备 1–20 个单层或多层实验，各自生成独立 job。仅写离线目录，用 reopen_job 按需载入核验。"""
    if not 1 <= len(designs) <= 20:
        raise ValueError("批量任务数量应为 1–20")
    stacks = [normalize(d) for d in designs]
    return {"jobs": [create(d) for d in stacks]}


@mcp.tool()
def rebuild_job(job: str) -> dict:
    """用当前库中唯一匹配的完整材料名重建旧版 job，打开并核验新副本，保留原件。"""
    with desktop:
        return ui.draw(read_job(job))


@mcp.tool()
def reopen_job(job: str) -> dict:
    """按本工具返回的完整 job 名称重新打开生成的器件，选中物理层并核对网格。"""
    with desktop:
        return ui.open_job(job)


@mcp.tool()
def editor_view() -> Image:
    """返回运行中的 BitsAssembler 主窗口截图，供核对器件图形、图层及网格。"""
    with desktop:
        main = ui.unique(ui.frames(), "BitsAssembler 主窗口")
        output = BytesIO()
        ui.screenshot(main).save(output, format="png")
        return Image(data=output.getvalue(), format="png")


if __name__ == "__main__":
    mcp.run(transport="stdio")
