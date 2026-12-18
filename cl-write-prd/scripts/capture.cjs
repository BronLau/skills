// Pass in the caller's Playwright browser and locator. No browser profile or credentials are loaded here.
const { mkdir, writeFile } = require('node:fs/promises');
const { dirname, extname } = require('node:path');

const DPR = 2;
const PNG = Buffer.from('89504e470d0a1a0a', 'hex');

function createContext(browser, options = {}) {
  return browser.newContext({ ...options, deviceScaleFactor: DPR });
}

async function capturePng(locator, file, { columnWidth = 800 } = {}) {
  if (extname(file).toLowerCase() !== '.png') throw new Error('输出文件须使用 .png 扩展名');
  if (!Number.isSafeInteger(columnWidth) || columnWidth < 1) throw new Error('正文可用宽度须为正整数');

  await locator.scrollIntoViewIfNeeded();
  const box = await locator.evaluate(async element => {
    await document.fonts.ready;
    const { width, height } = element.getBoundingClientRect();
    return { width, height, dpr: window.devicePixelRatio };
  });
  if (box.dpr !== DPR) throw new Error(`当前 DPR 为 ${box.dpr}，请在原生 2× 上下文中复现目标状态`);

  const png = await locator.screenshot({
    type: 'png', scale: 'device', animations: 'disabled', caret: 'hide'
  });
  if (png.length < 33 || !png.subarray(0, 8).equals(PNG) || png.toString('ascii', 12, 16) !== 'IHDR') {
    throw new Error('截图不是 PNG，请切换原生 PNG 截图方式');
  }
  const width = png.readUInt32BE(16);
  const height = png.readUInt32BE(20);
  // Playwright may round each edge of a fractional bounding box out to a CSS pixel.
  const matches = (pixels, css) =>
    css > 0 && pixels > 0 && Math.abs(pixels / DPR - css) < 2 && pixels % DPR === 0;
  if (!matches(width, box.width) || !matches(height, box.height)) {
    throw new Error(`截图 ${width}×${height} 与区域 ${box.width}×${box.height} CSS px 不符，请检查布局和倍率`);
  }

  // Use the captured rectangle, including edge rounding, to avoid a 1 px resample.
  const displayWidth = Math.min(columnWidth, width / DPR);
  const displayHeight = Math.round(height * displayWidth / width);
  if (displayWidth < 1 || displayHeight < 1) throw new Error('截图显示区域过小，请重新取景');
  await mkdir(dirname(file), { recursive: true });
  await writeFile(file, png, { flag: 'wx' });
  return { file, width, height, displayWidth, displayHeight, scale: displayWidth / width };
}

module.exports = { createContext, capturePng };
