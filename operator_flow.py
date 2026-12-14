"""Persist operator handoffs separately from editor actions and machine state."""
from datetime import datetime
import json
import sqlite3
from contextlib import contextmanager
from uuid import uuid4

from design import JOBS, read_job
from workflow import profiles


@contextmanager
def _store():
    JOBS.mkdir(exist_ok=True)
    db = sqlite3.connect(JOBS / "operator.sqlite3")
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, job TEXT NOT NULL, active INTEGER NOT NULL, data TEXT NOT NULL
            )""")
            yield db
    finally:
        db.close()


def _find(db, job):
    row = db.execute("SELECT data FROM runs WHERE job=? ORDER BY id DESC LIMIT 1", (job,)).fetchone()
    return json.loads(row[0]) if row else None


def _step(action, pages, *, choices=None, layer=None):
    step = {"action": action, "manual_pages": pages, "owner": "operator"}
    if choices:
        step["choices"] = choices
    if layer:
        step.update(layer)
    return step


def _steps(stack, inks, long_idle):
    steps = [
        _step("请核对现场、气路、油水分离器、托架触点和本机参数。连接会触发初始化，确认作业区已清空。", "6–13, 18–20"),
        _step("请安装并固定本次基底，核对实际厚度、位置与方向。后续套印保持基底不动。", "11, 32, 66"),
    ]
    last = None
    for n, layer in enumerate(stack.layers, 1):
        ink = layer.material
        info = {"layer": n, "label": layer.label, "material": ink, "pitch_um": layer.pitch_um}
        if last != ink:
            choices = ["专用墨盒", "复用墨路"]
            if last is None:
                choices.insert(0, "同墨续用")
            action = (f"当前需要 {ink}。请选择实际装墨方式。" if last is None else
                      f"第 {n} 层材料从 {last} 变为 {ink}。请选择更换方式，暂不操作。")
            steps.append(_step(action, "12, 47–51", choices=choices, layer=info))
            steps.append(_step(f"请核对已装材料为 {ink}，喷头匹配 {inks[ink]['head']}，清洁位置及波形已核实。"
                               "按现场流程完成所需清洗和喷孔测试，确认有可用连续喷孔。", "32–33, 51–61", layer=info))
        steps.append(_step(f"请复核 {layer.label} 层的喷孔与相机对齐、{layer.pitch_um} μm 网格和起始位置。"
                           "换墨盒或改网格后重新核对校准。", "62–66", layer=info))
        steps.append(_step(f"请报告第 {n} 层 {layer.label} 的现场结果。只有本层和所需后处理均完成、"
                           "设备已停止运动且可进行下一步时，才回复“本层完成”。", "28–33, 96",
                           choices=["本层完成"], layer=info))
        last = ink
    steps.extend([
        _step("请核实平台和吸附状态，按现场规程取下样品；如使用紫外灯，确认已取出。", "6, 11, 14"),
        _step("请清理残墨、接墨件和废液，按墨水要求保存喷头与墨盒。常规收尾不默认执行换墨冲洗。", "7, 12–13, 47–49"),
        _step("请按本机规程确认本次收尾、气源和电源状态。", "6–9"),
    ])
    if long_idle:
        steps.append(_step("请核实长期停用的断电与保管要求，记录墨水批次、保存方式和停用日期。", "6, 47–49"))
    return steps


def _change_steps(step, choice):
    info = {k: step[k] for k in ("layer", "label", "material", "pitch_um")}
    target = info["material"]
    if choice == "同墨续用":
        return [_step(f"请确认现用墨水是 {target}，余量、气泡和清洁棉吸液状态正常。", "12, 47–49", layer=info)]
    steps = [_step("请先确认设备已停止运动、允许人工更换。按现场规程取下并妥善处理原墨盒。", "47–51", layer=info)]
    if choice == "复用墨路":
        steps += [
            _step("请核实两种墨水的指定溶剂与相容性，按第 48 页完成墨囊换墨清洗。", "48", layer=info),
            _step("请按原墨、待换墨对应溶剂的顺序完成喷头换墨清洗，确认现场清洗结束且可再次更换。", "48, 51–54", layer=info),
        ]
    steps += [
        _step(f"请更换适用于 {target} 的清洁棉芯，确认安装到位。", "12, 51", layer=info),
        _step(f"请装好 {target} 墨盒，核对标签、固定和排泡情况，保持基底位置不变。", "47–51", layer=info),
    ]
    return steps


def _view(run):
    current = run["remaining"][0] if run["remaining"] else None
    status = run["status"]
    result = {"job": run["job"], "run_id": run["run_id"], "status": status,
              "confirmed": run["confirmed"], "last_event": run["events"][-1] if run["events"] else None,
              "source": "operator_report_only"}
    if status in ("completed", "cancelled"):
        return result
    choices = current.get("choices", ["已完成"]) if status == "waiting" else ["恢复"]
    return {**result, "token": run["token"], "current": current,
            "replies": choices + ["暂停", "异常", "取消流程"],
            "instruction": "仅提示当前项后等用户回复。暂停或异常时先处理问题，恢复仍停在原项。"}


def begin(job, long_idle=False):
    with _store() as db:
        previous = _find(db, job)
        if previous and previous["remaining"]:
            return _view(previous)
        stack = read_job(job)
        inks = profiles()["inks"]
        for layer in stack.layers:
            if layer.material not in inks or not inks[layer.material]["waveform_present"]:
                raise ValueError(f"请先核对 {layer.label} 层的完整材料名和波形：{layer.material}")
        if len({inks[layer.material]["head"] for layer in stack.layers}) != 1:
            raise ValueError("不同喷头配置需拆分作业")
        run = {"job": job, "run_id": uuid4().hex, "token": uuid4().hex, "confirmed": 0,
               "status": "waiting", "remaining": _steps(stack, inks, long_idle), "events": []}
        db.execute("INSERT INTO runs(job, active, data) VALUES (?,1,?)", (job, json.dumps(run)))
        return _view(run)


def progress(job=None):
    with _store() as db:
        if job is None:
            rows = db.execute("SELECT data FROM runs WHERE active=1 ORDER BY id DESC")
            return {"active": [_view(json.loads(row[0])) for row in rows]}
        run = _find(db, job)
        if not run:
            raise ValueError("该 job 尚未启动人工协作流程")
        return _view(run)


def reply(job, token, words):
    words = words.strip().rstrip("。！!")
    with _store() as db:
        run = _find(db, job)
        if not run or run["token"] != token or not run["remaining"]:
            raise ValueError("流程已变化或结束，请重新查询当前步骤。未推进。")
        step = run["remaining"][0]
        if words == "取消流程":
            run["status"] = "cancelled"
            run["remaining"].clear()
        elif words == "异常" or words.startswith("异常："):
            run["status"] = "blocked"
        elif words == "暂停":
            run["status"] = "paused"
        elif run["status"] != "waiting":
            if words != "恢复":
                raise ValueError("请先处理现场问题并回复“恢复”，当前项仍需单独确认")
            run["status"] = "waiting"
        else:
            choices = step.get("choices", ["已完成", "完成", "换好了", "已换好"])
            if words not in choices or ("换好" in words and "请更换" not in step["action"] and "请装好" not in step["action"]):
                raise ValueError(f"本项未确认，请按当前提示回复：{_view(run)['replies']}")
            run["remaining"].pop(0)
            if words in ("同墨续用", "专用墨盒", "复用墨路"):
                run["remaining"][:0] = _change_steps(step, words)
            run["confirmed"] += 1
            if not run["remaining"]:
                run["status"] = "completed"
        run["events"].append({"time": datetime.now().astimezone().isoformat(timespec="seconds"),
                              "step": step, "reply": words, "status": run["status"]})
        run["token"] = uuid4().hex
        db.execute("UPDATE runs SET active=?, data=? WHERE job=? AND active=1",
                   (bool(run["remaining"]), json.dumps(run, ensure_ascii=False), job))
        return _view(run)
