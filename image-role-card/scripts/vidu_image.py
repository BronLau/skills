#!/usr/bin/env python3
"""Generate a reference-based image via Vidu's GPT-Image-2.6 API."""

import argparse
import base64
import json
import math
import os
import re
import sys
import tempfile
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


DEFAULT_BASE_URL = "https://api.vidu.cn"
BASE_URLS = {DEFAULT_BASE_URL, "https://api.vidu.com"}
DEFAULT_MODEL = "i2.6-sunburst-bytoken"
MODELS = {DEFAULT_MODEL, "i2.6-flare-bytoken"}
DEFAULT_CONFIG = Path.home() / ".config" / "image-role-card" / "vidu.json"
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_OUTPUT_BYTES = 64 * 1024 * 1024
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


class ViduError(Exception):
    pass


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.has_header("Authorization") or urlsplit(newurl).scheme != "https":
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def load_config(path):
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        config = {}
    except (ValueError, OSError):
        raise ViduError("无法读取 Vidu 配置，请检查文件权限和 JSON 格式。") from None
    if not isinstance(config, dict):
        raise ViduError("Vidu 配置必须是 JSON 对象。")
    api_key = config.get("api_key", "")
    model = config.get("model", DEFAULT_MODEL)
    base_url = config.get("base_url", DEFAULT_BASE_URL)
    if not all(isinstance(value, str) for value in (api_key, model, base_url)):
        raise ViduError("Vidu 配置的 api_key、model 和 base_url 必须是字符串。")
    api_key, model = api_key.strip(), model.strip()
    base_url = base_url.strip().rstrip("/")
    if model not in MODELS:
        raise ViduError("Vidu 配置的 model 必须是 i2.6-sunburst-bytoken 或 i2.6-flare-bytoken。")
    if base_url not in BASE_URLS:
        raise ViduError("Vidu 配置的 base_url 必须是 https://api.vidu.cn 或 https://api.vidu.com。")
    if api_key and (not re.fullmatch(r"[!-~]+", api_key) or api_key in model):
        raise ViduError("请检查 Vidu 配置中的 API Key 格式。")
    return api_key, model, base_url


def image_format(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp", "webp"
    raise ViduError("图片格式无法识别，仅支持 PNG、JPEG 和 WebP。")


def build_request(model, prompt_path, reference_paths):
    if not 1 <= len(reference_paths) <= 16:
        raise ViduError("Vidu GPT-Image-2.6 每次需要 1 至 16 张参考图。")
    try:
        prompt = prompt_path.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError):
        raise ViduError("无法读取 UTF-8 提示词文件。") from None
    if not 1 <= len(prompt) <= 32_000:
        raise ViduError("提示词须包含 1 至 32000 个字符。")
    images = []
    for index, path in enumerate(reference_paths, 1):
        try:
            if not path.is_file():
                raise OSError
            data = path.read_bytes()
        except OSError:
            raise ViduError(f"无法读取第 {index} 张本地参考图。") from None
        _, mime_subtype = image_format(data)
        encoded = base64.b64encode(data).decode("ascii")
        images.append({"image_url": f"data:image/{mime_subtype};base64,{encoded}"})
    payload = {
        "model": model,
        "prompt": prompt,
        "images": images,
        "n": 1,
        "size": "2560x1440",
        "quality": "high",
        "input_fidelity": "high",
        "output_format": "png",
        "response_format": "url",
    }
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def read_response(opener, request, operation, limit, timeout=45):
    try:
        with opener.open(request, timeout=timeout) as response:
            data = response.read(limit + 1)
    except HTTPError as error:
        raise ViduError(f"{operation}失败（HTTP {error.code}）。") from None
    except (URLError, OSError, HTTPException):
        raise ViduError(f"{operation}时连接失败或超时。") from None
    if len(data) > limit:
        raise ViduError(f"{operation}返回的数据超过大小上限。")
    return data


def vidu_json(opener, base_url, api_key, path, operation, body=None, timeout=45):
    request = Request(
        f"{base_url}/ent/v1/async/{path}",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    data = read_response(opener, request, operation, MAX_JSON_BYTES, timeout)
    try:
        result = json.loads(data)
    except ValueError:
        raise ViduError(f"{operation}未返回有效 JSON。") from None
    if not isinstance(result, dict):
        raise ViduError(f"{operation}返回的格式不符合预期。")
    return result


def wait_for_task(opener, base_url, api_key, task_id, wait_seconds):
    deadline = time.monotonic() + wait_seconds
    while (remaining := deadline - time.monotonic()) > 0:
        task = vidu_json(
            opener, base_url, api_key, f"viduv/images/tasks/{task_id}", "查询任务", timeout=min(remaining, 30)
        )
        state = task.get("state")
        if state == "success":
            return task
        if state in ("failed", "cancelled", "canceled"):
            code = str(task.get("code") or task.get("err_code") or "")
            detail = f"（错误码 {code}）" if IDENTIFIER.fullmatch(code) and api_key not in code else ""
            raise ViduError(f"Vidu 任务生成失败或已取消{detail}。")
        if state not in ("created", "pending", "queued", "queueing", "processing"):
            raise ViduError("Vidu 返回了未知的任务状态。")
        time.sleep(max(0, min(5, deadline - time.monotonic())))
    raise ViduError("等待超时，任务可能仍在运行。请用 --task-id 继续查询。")


def save_result(opener, task, output_stem):
    try:
        url = task["data"][0]["url"]
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            raise ValueError
        request = Request(url)
    except (KeyError, IndexError, TypeError, ValueError):
        raise ViduError("Vidu 任务成功，但没有可下载的 HTTPS 图片地址。") from None
    data = read_response(opener, request, "下载图片", MAX_OUTPUT_BYTES)
    extension, _ = image_format(data)
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_stem.parent) as directory:
        temp = Path(directory) / "image"
        temp.write_bytes(data)
        version = 1
        while True:
            suffix = "" if version == 1 else f"_v{version}"
            output = output_stem.with_name(f"{output_stem.name}{suffix}.{extension}")
            try:
                os.link(temp, output)
                return output
            except FileExistsError:
                version += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--check-config", action="store_true", help="Check configuration without contacting Vidu")
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--output-stem", type=Path, help="Output path without the image extension")
    parser.add_argument("--task-id", help="Resume polling and downloading an existing task")
    parser.add_argument("--wait-seconds", type=int, default=300)
    args = parser.parse_args()
    task_id = None
    try:
        api_key, model, base_url = load_config(args.config)
        if args.check_config:
            print(json.dumps({"configured": bool(api_key), "model": model}))
            return 0
        if not api_key:
            raise ViduError("请在本地 Vidu 配置文件中填写 api_key。")
        if args.output_stem is None or args.wait_seconds <= 0:
            parser.error("--output-stem is required and --wait-seconds must be positive")
        opener = build_opener(SafeRedirect())
        if args.task_id:
            if not IDENTIFIER.fullmatch(args.task_id) or api_key in args.task_id:
                parser.error("invalid --task-id")
            task_id = args.task_id
        else:
            if not args.prompt_file or not args.reference:
                parser.error("--prompt-file and at least one --reference are required to create a task")
            body = build_request(model, args.prompt_file, args.reference)
            created = vidu_json(opener, base_url, api_key, "images/edits", "提交任务", body)
            received_id = created.get("task_id")
            if not isinstance(received_id, str) or not IDENTIFIER.fullmatch(received_id) or api_key in received_id:
                raise ViduError("提交后未收到有效任务 ID。请在 Vidu 控制台核对任务再重试。")
            task_id = received_id
            if created.get("model", model) != model:
                raise ViduError("Vidu 返回的模型与配置不符，请核对实际模型后再继续。")
        print(f"Vidu task_id: {task_id}", file=sys.stderr, flush=True)
        task = wait_for_task(opener, base_url, api_key, task_id, args.wait_seconds)
        if task.get("model", model) != model:
            raise ViduError("Vidu 返回的模型与配置不符，请核对实际模型后再继续。")
        output = save_result(opener, task, args.output_stem)
        result = {"task_id": task_id, "model": model, "path": str(output.resolve())}
        units = task.get("compute_units")
        if type(units) in (int, float) and math.isfinite(units):
            result["compute_units"] = units
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ViduError, OSError, KeyboardInterrupt) as error:
        detail = str(error) if isinstance(error, ViduError) else "操作中断。" if isinstance(error, KeyboardInterrupt) else "无法写入输出文件。"
        task_note = f"（task_id: {task_id}）" if task_id else ""
        print(f"{detail}{task_note}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
