# 页面截图与占位

## 确定素材范围

- 新写或整体更新“页面设计”时，默认同步已确认的 HTML 原型卡片和本节截图，使用同一版本。仅在能确认版本和内容相符时复用已有素材。
- 只补图、换图或修改单页时，仅处理指定位置，保留其他页面及共享卡片。使用本次确认的原型，卡片版本不同或无法核实时在回复中说明，不宣称整节同版。
- 用户明确指定的素材和范围优先。仅更新附件不自动重截其他页面，已知版本差异在回复中说明。手动配图时跳过自动截图，为待配图位置准备占位。

## 自动截图

1. 使用已确认的原型 URL 或本地 HTML。保持原 CSS 视口、布局和 100% 页面缩放，用设备像素比 2 渲染，直接输出无损 PNG。已有同版且符合清晰度要求的截图可复用。当前工具仅返回 1× 或 JPEG 时，优先换用能原生截取 2× PNG 的工具并复现相同状态。
2. 用演示数据进入目标状态，等字体、图片和布局稳定，移开无关悬浮提示和文字选区。一张图表达一个主要状态。优先截元素或区域，整页按应用边界取景，弹窗和控件保留少量上下文。仅在裁切已保存的位图时将 CSS 坐标乘以设备倍率。
3. 核对实际 PNG 文件头和像素宽高，均应为取景区域 CSS 尺寸的两倍，允许边界取整。不要放大 1× 位图、经过 JPEG 中转、改扩展名或修改原型布局。不得用生成图或 SVG 代替截图。
4. 查看原图及 [正文显示尺寸](lark-editing.md#截图显示尺寸) 下的效果，检查文案、控件、边界和细线。取景或清晰度不合格先重截。无法访问原型、无法复现或仍无合格图片时保留已有素材，空缺处准备占位，并说明原因。

### 用 Playwright 截图

在 Node.js Playwright 环境中调用 [capture.cjs](../scripts/capture.cjs)。以下为异步函数内的示例，`skillDir` 是本技能绝对路径。传入已启动的浏览器、原型视口和地址，输出到任务目录下的新文件。复用已有 2× 页面时直接调用 `capturePng`。

```js
const { createContext, capturePng } = require(skillDir + '/scripts/capture.cjs')
const context = await createContext(browser, { viewport })
try {
  const page = await context.newPage()
  await page.goto(prototypeUrl)
  // 在此复现目标交互，下例以已打开的弹窗为例。
  const dialog = page.getByRole('dialog', { name: '创建人物形象' })
  const shot = await capturePng(dialog, 'screenshots/dialog.png', { columnWidth: 800 })
  console.log(shot)
} finally {
  await context.close()
}
```

## 占位格式

用简短描述写清复现步骤与取景范围。整段文字用黄色，保留默认背景。截图与占位共用同一图名，已有图名不重复添加。

```xml
<p><span text-color="yellow">截图内容描述：&lt;页面入口、前置状态、触发操作、关键组件和建议截图范围&gt;。</span></p>
<p align="center"><span text-color="gray">「&lt;截图名称&gt;」</span></p>
```

插图、移除占位和处理写入异常统一按 [飞书编辑规则](lark-editing.md) 执行。
