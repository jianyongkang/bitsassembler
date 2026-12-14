"""Inspect and drive only the BitsAssembler desktop application."""
import ctypes
from pathlib import Path
import re
import shutil
import subprocess
import time

from PIL import ImageGrab
import win32api
import win32con as c
import win32gui as g
import win32process as proc
import pywintypes
from design import JOBS, Design, Stack, create, read_job
from profiles import DOCUMENTS, normalize

ctypes.windll.user32.SetProcessDPIAware()
ROOT = Path(__file__).resolve().parent
EXE = ROOT / "runtime/bin/BitsAssembler.exe"
LIB = DOCUMENTS / "OtherPrintLib.pretty"
VERSION = "BitsAssembler-v1.7.0"
PAGE = ("器件设计", "Component Design")


def children(parent=0, visible=True):
    out = []
    def collect(hwnd, _):
        if not visible or g.IsWindowVisible(hwnd):
            out.append(hwnd)
    if parent:
        g.EnumChildWindows(parent, collect, None)
    else:
        g.EnumWindows(collect, None)
    return out


def windows():
    matches = []
    for hwnd in children():
        try:
            pid = proc.GetWindowThreadProcessId(hwnd)[1]
            handle = win32api.OpenProcess(c.PROCESS_QUERY_INFORMATION | c.PROCESS_VM_READ, False, pid)
            try:
                path = proc.GetModuleFileNameEx(handle, 0)
            finally:
                handle.Close()
            if Path(path).name.lower() == "bitsassembler.exe":
                matches.append(hwnd)
        except pywintypes.error:
            continue
    return matches


def wait_for(test, message, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = test()
        if result:
            return result
        time.sleep(0.08)
    raise RuntimeError(f"{message}；当前窗口：{[g.GetWindowText(h) for h in windows()]}")


def unique(items, label):
    found = list(items)
    if len(found) != 1:
        raise RuntimeError(f"{label} 应唯一，实际找到 {len(found)} 个")
    return found[0]


def send(h, msg, w=0, l=0):
    return g.SendMessageTimeout(h, msg, w, l, c.SMTO_ABORTIFHUNG, 2000)[1]


def read_text(h):
    buf = ctypes.create_unicode_buffer(512)
    send(h, c.WM_GETTEXT, len(buf), ctypes.addressof(buf))
    return buf.value


def control(parent, number, cls):
    return unique((h for h in children(parent) if g.GetDlgCtrlID(h) == number
                   and g.GetClassName(h) == cls), f"{cls} #{number}")


def frames():
    return [h for h in windows() if g.GetClassName(h) == "wxMDIFrameNR"]


def start():
    if not windows():
        if not EXE.is_file():
            raise RuntimeError("未找到 runtime/bin/BitsAssembler.exe，请先打开原厂 1.7.0 软件")
        subprocess.Popen([str(EXE)], cwd=EXE.parent, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wait_for(frames, "启动未完成，请检查原厂软件提示", 20)
    main = unique(frames(), "BitsAssembler 主窗口")
    if not g.GetWindowText(main).startswith(VERSION + " - "):
        raise RuntimeError("仅验证过 BitsAssembler 1.7.0")
    if not g.IsWindowEnabled(main):
        raise RuntimeError(f"请先处理软件中的对话框：{status()}")
    if g.IsIconic(main):
        g.ShowWindow(main, c.SW_RESTORE)
    return main


def status():
    return {"windows": [{"title": g.GetWindowText(h), "enabled": bool(g.IsWindowEnabled(h))}
                        for h in windows() if g.GetClassName(h) in ("wxMDIFrameNR", "#32770")],
            "library": str(LIB)}


def select_design():
    main = start()
    frame = unique((h for h in children(main) if g.GetClassName(h) == "wxMDIChildFrameNR"
                    and g.GetWindowText(h).startswith(PAGE)), "器件设计子窗口")
    def active():
        return f"[{g.GetWindowText(frame)}]" in g.GetWindowText(main)
    if not active():
        bar = unique((h for h in children(main) if g.GetClassName(h) == "ToolbarWindow32"
                      and g.GetParent(h) == main), "导航栏")
        # v1.7.0: verify the Component Design command is the second tab.
        if send(bar, c.WM_USER + 25, 7093) != 1:  # TB_COMMANDTOINDEX
            raise RuntimeError("导航栏与 1.7.0 不匹配")
        g.PostMessage(main, c.WM_COMMAND, 7093, bar)
        wait_for(active, "未进入器件设计")
    return main, frame


def load_name(main, frame, name):
    if g.GetWindowText(frame).endswith(" - " + name):
        return
    old_layers = [h for h in children(frame) if g.GetDlgCtrlID(h) == 6205]
    pid = proc.GetWindowThreadProcessId(main)[1]
    def load_dialog():
        return [h for h in windows() if proc.GetWindowThreadProcessId(h)[1] == pid
                and g.GetClassName(h) == "#32770" and g.IsWindowEnabled(h)
                and g.GetWindowText(h).lower() in ("加载器件", "load component")]
    # Command ID read from the native Load submenu, not a screen coordinate.
    g.PostMessage(frame, c.WM_COMMAND, 6702, 0)
    dlg = unique(wait_for(load_dialog, "未出现加载器件框；如有未保存内容请先处理"), "加载器件")
    edit = unique((h for h in children(dlg) if g.GetClassName(h) == "Edit"), "器件名")
    ok = control(dlg, 5100, "Button")
    if g.GetWindowText(ok).replace("&", "").lower() not in ("确定", "ok"):
        raise RuntimeError("未识别加载按钮")
    send(edit, c.WM_SETTEXT, 0, name)
    if read_text(edit) != name:
        raise RuntimeError("器件名回读不一致")
    g.PostMessage(ok, c.BM_CLICK, 0, 0)
    wait_for(lambda: g.IsWindowEnabled(main) and g.GetWindowText(frame).endswith(" - " + name)
             and name in g.GetWindowText(main) and not any(map(g.IsWindow, old_layers)),
             "器件未加载", 10)


def layer_properties(frame, rows, pos):
    pid = proc.GetWindowThreadProcessId(frame)[1]
    def dialog():
        return [h for h in windows() if proc.GetWindowThreadProcessId(h)[1] == pid
                and g.GetClassName(h) == "#32770"
                and g.GetWindowText(h).lower() in ("层属性", "layer properties", "layer property")]
    g.PostMessage(rows, c.WM_LBUTTONDOWN, 1, pos)
    g.PostMessage(rows, c.WM_LBUTTONUP, 0, pos)
    dlg = unique(wait_for(dialog, "未检测到层属性窗口"), "层属性")
    cancel = control(dlg, 5101, "Button")
    try:
        edits = [read_text(h) for h in children(dlg) if g.GetClassName(h) == "Edit"]
        combos = [read_text(h) for h in children(dlg) if g.GetClassName(h) == "ComboBox"]
        if len(edits) < 2 or len(combos) != 2:
            raise RuntimeError("层属性控件不匹配")
        return {"label": edits[0], "pitch_um": float(edits[1]), "material": combos[0],
                "process": combos[1]}
    finally:
        g.PostMessage(cancel, c.BM_CLICK, 0, 0)
        wait_for(lambda: not g.IsWindow(dlg), "层属性窗口未关闭")


def select_physical(frame, layer, index):
    pitch_um = layer.pitch_um
    # wx recreates the layer controls *after* changing the document title.
    def layer_layout():
        try:
            abstract = control(frame, 6204, "wxWindowNR")
            physical = control(frame, 6205, "wxWindowNR")
            rows = unique((h for h in children(physical)
                           if g.GetWindowText(h) == "wxdataviewctrlmainwindow"), "物理层列表")
            # Two abstract layers give the row height at the current DPI.
            height = g.GetClientRect(abstract)[3] // 2
            _, _, width, total = g.GetClientRect(rows)
            if 12 <= height <= 80 and width >= 5 * height and total >= height*(index+1):
                return rows, height
        except (RuntimeError, pywintypes.error):
            return None
    grid = control(frame, 6140, "ComboBox")
    last_click = 0
    def checked_grid():
        nonlocal last_click
        layout = layer_layout()
        if not layout:
            return
        if time.monotonic() - last_click > 0.8:
            rows, row_height = layout
            pos = win32api.MAKELONG(row_height * 3 // 2, row_height * index + row_height // 2)
            g.PostMessage(rows, c.WM_LBUTTONDOWN, 1, pos)
            g.PostMessage(rows, c.WM_LBUTTONUP, 0, pos)
            last_click = time.monotonic()
            return
        text = read_text(grid)
        value = re.match(r"(\d+[.,]\d+)\s*(?:毫米|mm)", text)
        if value and abs(float(value[1].replace(",", "."))*1000 - pitch_um) < 0.01:
            return text
    grid_text = wait_for(checked_grid, f"{layer.label} 网格回读与设计 {pitch_um} μm 不一致")
    rows, height = wait_for(layer_layout, "图层控件已改变")
    if not 9 <= g.GetClientRect(rows)[2] / height <= 10.5:
        raise RuntimeError("图层栏宽度与已验证布局不符，停止读取属性")
    pos = win32api.MAKELONG(round(height * 4.72), index * height + height // 2)
    values = layer_properties(frame, rows, pos)
    if (values["label"] != layer.label or values["material"] != layer.material
            or values["pitch_um"] != pitch_um or values["process"].lower() not in ("喷墨", "inkjet printing", "inkjet")):
        raise RuntimeError(f"层属性不符：期望 {layer.label}/{layer.material}/{pitch_um}，实际 {values}，请重新生成")
    return {**values, "grid_readback": grid_text}


def screenshot(main):
    if g.IsIconic(main):
        g.ShowWindow(main, c.SW_RESTORE)
    image = ImageGrab.grab(window=main)
    image.thumbnail((1600, 1100))
    return image


def open_job(name: str):
    design = read_job(name)
    if normalize(design) != design:
        raise ValueError("旧设计使用材料简称，可能触发软件默认值；请用 rebuild_job 创建校正副本")
    folder = JOBS / name
    target = LIB / f"{name}.component"
    source = folder / target.name
    main, frame = select_design()
    if not target.exists():
        # Publish the index last. Never replace files in the user's library.
        shutil.copytree(folder / name, LIB / name)
        with target.open("xb") as out:
            out.write(source.read_bytes())
    elif any((LIB / p.relative_to(folder)).read_bytes() != p.read_bytes()
             for p in [source, *(folder / name).glob("*.layer")]):
        raise RuntimeError("器件已在软件内修改，请用新任务名生成")
    load_name(main, frame, name)
    layers = [select_physical(frame, layer, i) for i, layer in enumerate(design.layers)]
    # Allow the wx canvas to finish repainting after the grid change.
    time.sleep(0.3)
    preview = folder / "BitsAssembler.png"
    screenshot(main).save(preview)
    return {"job": name, "title": g.GetWindowText(main), "grid_readback": layers[-1]["grid_readback"],
            "layers_readback": layers,
            "library_component": str(target), "screenshot": str(preview),
            "status": "opened_in_editor"}


def draw(design: Design | Stack):
    result = create(normalize(design.stack() if isinstance(design, Design) else design))
    try:
        return result | open_job(result["job"])
    except Exception as exc:
        raise RuntimeError(f"已生成 {result['job']}，软件核验未完成：{exc}") from exc
