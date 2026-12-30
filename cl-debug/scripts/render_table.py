#!/usr/bin/env python3
"""把本批任务的脱敏诊断结果渲染为独立的对话片段。只读标准输入和内置模板。"""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

CST = timezone(timedelta(hours=8))
TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "result-table.html"
FINAL = {"成功", "失败", "处理中", "待处理", "待确认", "已取消", "已过期", "状态未确认"}
UNRESOLVED = {"未匹配", "多义", "仅映射", "未核实"}
NUMBER = re.compile(r"[a-zA-Z0-9][\w.:-]{0,191}", re.ASCII)
PRIVATE = re.compile(r"(?i)https?://|data:\w+/|(?:bearer|authorization|cookie)\s*[:= ]|"
                     r"(?:access[_-]?key|api[_-]?key|password|secret|token|signature)\s*[:=]|"
                     r"[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)")
STEP = {"stage", "status", "model", "channel", "external", "proof", "start", "end", "seconds"}
ROW = STEP | {"input", "user_input_id", "kind", "reason", "recovery", "warning", "delivery", "action", "steps"}
HEADER = {"env", "checked_at", "view", "note", "rows", "threshold_seconds"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, allowed):
    require(isinstance(obj, dict) and obj.keys() <= allowed, "结构或字段不符，请只提供允许的摘要字段")


def short(value):
    require(isinstance(value, str) and 0 < len(value.strip()) <= 240 and
            not PRIVATE.search(value) and not any(ord(c) < 32 for c in value),
            "请检查摘要中的链接、隐私、凭据、长度或空字段")
    return value.strip()


def identifier(value):
    require(isinstance(value, str) and NUMBER.fullmatch(value), "编号必须是完整的原始字符串")
    return value


def timestamp(value):
    require(isinstance(value, str), "时间必须是北京时间字符串")
    try:
        t = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("时间格式应为 YYYY-MM-DD HH:MM:SS") from None
    require(len(value) >= 19 and t.utcoffset() in (None, CST.utcoffset(None)),
            "时间必须包含日期和时分秒，使用北京时间")
    return int(t.replace(tzinfo=CST).timestamp())


def normalize(data):
    fields(data, HEADER)
    require(data.get("env") in ("testing", "production"), "缺少已核实的环境")
    cutoff = timestamp(data.get("checked_at"))
    view = data.get("view", "overview")
    require(view in ("overview", "timing", "failure", "path"), "展示类型无效")
    threshold = data.get("threshold_seconds", 1200)
    require(type(threshold) is int and threshold > 0, "长耗时阈值必须是正整数秒")
    rows = data.get("rows")
    require(isinstance(rows, list) and rows, "没有排查明细")

    def event(item, is_step=False):
        fields(item, STEP if is_step else ROW)
        result = {}
        for k, v in item.items():
            if k in ("user_input_id", "input", "external"):
                result[k] = identifier(v)
            elif k in ("start", "end"):
                result[k] = timestamp(v)
                require(result[k] <= cutoff, "事件时间超过核查时间")
            elif k == "seconds":
                require(type(v) is int and v >= 0, "耗时必须是非负整数秒")
                result[k] = v
            elif k == "steps":
                require(isinstance(v, list), "steps 应为数组")
                result[k] = [event(s, True) for s in v]
            else:
                result[k] = short(v)
        if is_step:
            require("stage" in result, "阶段缺少名称")
        elif result.get("status") != "成功":
            require("seconds" not in result and "end" not in result,
                    "主任务的 end 和 seconds 只用于成功交付，其他时间请填入 steps")
        if "start" in result and "end" in result:
            duration = result["end"] - result["start"]
            require(duration >= 0 and duration == result.get("seconds", duration), "时间顺序或耗时不一致")
            result["seconds"] = duration
        return result

    tasks, links, known = [], [], {}
    for idx, row in enumerate(rows, 1):
        try:
            fields(row, ROW)
            given = identifier(row.get("input", row.get("user_input_id")))
            user_input_id = row.get("user_input_id")
            if user_input_id is not None:
                require(isinstance(user_input_id, str) and re.fullmatch(r"[0-9]+", user_input_id) and int(user_input_id) > 0,
                        "user_input_id 应为正整数字符串")
                user_input_id = str(int(user_input_id))
            if user_input_id in known:
                require(row.keys() <= {"input", "user_input_id"}, "别名只需 input 和 user_input_id，先核对并合并同一主任务的证据")
                ref = known[user_input_id]
            else:
                require(row.get("status") in (FINAL if user_input_id else UNRESOLVED), "匹配情况和主任务状态不一致")
                task = event(row)
                task["input"] = given
                ref = len(tasks)
                tasks.append(task)
                if user_input_id:
                    known[user_input_id] = ref
            links.append([given, ref])
        except ValueError as exc:
            raise ValueError(f"第 {idx} 条：{exc}") from None
    return {"env": data["env"], "checked": datetime.fromtimestamp(cutoff, CST).strftime("%Y-%m-%d %H:%M:%S"),
            "cutoff": cutoff, "view": view, "threshold": threshold, "links": links, "tasks": tasks,
            "note": short(data["note"]) if "note" in data else ""}


def render(data):
    payload = json.dumps(normalize(data), ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")
    fragment = TEMPLATE.read_text(encoding="utf-8").replace("__ROOT__", "cld-" + uuid4().hex)
    fragment = fragment.replace("__DATA__", payload)
    require(len(fragment.encode("utf-8")) < 1_000_000, "数表过大，请精简说明或分组展示，保留所有输入")
    return fragment


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="本轮可视化目录中的新 .html 片段")
    target = cli.parse_args().output
    try:
        require(target.suffix == ".html", "请指定 .html 文件")
        fragment = render(json.load(sys.stdin))
        with target.open("x", encoding="utf-8") as f:
            f.write(fragment)
    except (ValueError, OSError, TypeError, OverflowError) as exc:
        cli.error(str(exc))
    print(target.absolute())


if __name__ == "__main__":
    main()
