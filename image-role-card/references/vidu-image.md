# Vidu GPT-Image-2.6 配置

在本机的 `~/.config/image-role-card/vidu.json` 中填写 Vidu API Key 的 `api_key` 字段。首次配置时可从 [vidu.example.json](../vidu.example.json) 复制。填写后，技能在用户未指定其他工具时使用 Vidu。直接运行脚本时可通过 `--config` 指定其他本机配置路径。

- `model` 默认为 `i2.6-sunburst-bytoken`，也可改为 `i2.6-flare-bytoken`。
- `base_url` 默认为国内 `https://api.vidu.cn`；海外账户可用 `https://api.vidu.com`。

具备 Python 3.8 或更新版本、参考图文件和网络访问的宿主可以运行这个脚本。以下命令中的脚本路径以技能目录为准。配置检查在本地执行，只返回配置状态和模型。

```bash
python3 scripts/vidu_image.py --check-config
```

每个角色提交一次。将最终提示词写入 UTF-8 文件，按照提示词编号顺序传入 1–16 张本地参考图。为每张卡使用独立的目标文件名，脚本会添加图片扩展名。

```bash
python3 scripts/vidu_image.py \
  --prompt-file prompt.txt \
  --reference front.png \
  --reference back.png \
  --output-stem "角色卡/角色A"
```

此接口使用 Vidu 的异步图片编辑能力，默认生成一张 2560 × 1440 PNG，设置高质量和高参考保真度。提交后脚本输出任务 ID，轮询完成并保存图片。用实际成图执行技能中的视觉质检。生成按 Vidu 的 token 计费。

查询超时或下载失败时，用同一任务 ID 和原配置继续查询及下载。提交时报错且没有收到任务 ID 时，先在 Vidu 查看是否已生成任务，避免重复计费。

```bash
python3 scripts/vidu_image.py --task-id "实际任务ID" --output-stem "角色卡/角色A"
```

接口字段和模型 ID 见 [Vidu GPT-Image 接口文档](https://shengshu.feishu.cn/wiki/CAsYwG1H2i1io8kYKEKcHg6RnJg)。
