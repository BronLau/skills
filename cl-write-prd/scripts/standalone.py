"""Export a local HTML prototype using ./assets/ into one offline HTML file."""

import argparse
import base64
import json
import mimetypes
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote

# Reference paths use the prototype's assets directory, including inside JS.
STATIC = re.compile(r'(?<![\w./])\./assets/([\w./%-]+\.[a-zA-Z0-9]+)')
TEMPLATE = re.compile(r'\./assets/([\w./-]*)\$\{([^{}]+)\}([\w.-]*)')
CONCAT = re.compile(
    r"""["']\./assets/([\w./-]*)["']\s*\+\s*"""
    r"""([\w$]+(?:\.[\w$]+|\([^()\n]*\)|\[[^\]\n]+\])*)"""
    r"""(?:\s*\+\s*["'](\.[\w.-]+)["'])?"""
)
CSS_URL = re.compile(r"""url\(\s*['"]?([^'"\s)]+)['"]?\s*\)""", re.I)
CSS_IMPORT = re.compile(r"""@import\s*(["'])([^"']+)\1""", re.I)
MEDIA = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.avif', '.ico',
         '.mp4', '.webm', '.mov', '.mp3', '.wav', '.m4a', '.ogg', '.woff2',
         '.woff', '.ttf', '.otf'}
TEXT = {'.css': 'text/css', '.js': 'text/javascript'}

# Keep a single copy of each resource. Create dependencies before their consumers.
BOOT = r"""<!doctype html><meta charset="utf-8"><script>
(() => {
const urls = new Map();
window.__prdAsset = path => urls.get(path) || path;
function resolve(s) {
  return s.replace(/(?<![\w./])\.\/assets\/[\p{L}\p{N}_./%-]+\.[a-zA-Z0-9]+(?:\?[^"'\s`<>#)]*)?/gu,
    ref => urls.get(ref.split('?')[0]) || ref);
}
function add(path, type, data, text) {
  let body;
  if (text) body = resolve(data);
  else if (Uint8Array.fromBase64) body = Uint8Array.fromBase64(data);
  else {
    const bytes = atob(data);
    body = new Uint8Array(bytes.length);
    for (let i = 0; i < bytes.length; i++) body[i] = bytes.charCodeAt(i);
  }
  urls.set(path, URL.createObjectURL(new Blob([body], {type})));
}
"""
END = """document.open(); document.write(resolve(source)); document.close();
})();
</script>"""


def literal(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


def collect(source):
    """Return the prepared offline HTML and all local dependencies with source paths."""
    root = source.parent.resolve() / 'assets'
    if root.resolve() != root:
        raise ValueError('assets 目录不能指向原型目录外')
    assets = {}
    visiting = set()
    dynamic = set()

    def css_url(match, sheet):
        ref = match[1]
        if ref.startswith(('#', '/')) or ':' in ref:
            return match[0]
        filename, _, fragment = ref.partition('#')
        name = posixpath.normpath(posixpath.join(posixpath.dirname(sheet), filename.split('?')[0]))
        include(name)
        anchor = '#' + fragment if fragment else ''
        return f'url("./assets/{name}{anchor}")'

    def include(name):
        if name in assets:
            return
        file = (root / unquote(name)).resolve()
        if not file.is_relative_to(root) or file.suffix.lower() not in MEDIA | TEXT.keys():
            raise ValueError(f'不支持或越界的资源 {name}')
        if name in visiting:
            raise ValueError(f'资源循环引用 {name}')
        if not file.is_file():
            raise FileNotFoundError(file)
        visiting.add(name)
        text = None
        if file.suffix in TEXT:
            text = file.read_text(encoding='utf-8')
            if file.suffix == '.css':
                text = CSS_IMPORT.sub(r'@import url(\1\2\1)', text)
                text = CSS_URL.sub(lambda m: css_url(m, name), text)
            else:
                text = prepare(text)
        assets[name] = (file, text)
        visiting.remove(name)

    def prepare(s):
        # Expand local asset-directory constants used in template strings.
        for var, folder in re.findall(r"""const (\w+)\s*=\s*["'](\./assets/[\w/-]+/)["']""", s):
            s = s.replace('${' + var + '}', folder)
            s = re.sub(r'\b' + re.escape(var) + r"""\s*\+\s*["']([\w.-]+)["']""",
                       lambda m: literal(folder + m[1]), s)
        for name in STATIC.findall(s):
            include(name)

        def bind(m):
            prefix, _, suffix = m.groups()
            dynamic.add((prefix, suffix or ''))
            if m.re is TEMPLATE:
                return '${window.__prdAsset(`' + m[0] + '`)}'
            return 'window.__prdAsset(' + m[0] + ')'

        return CONCAT.sub(bind, TEMPLATE.sub(bind, s))

    html = prepare(source.read_text(encoding='utf-8'))
    # Limit unconstrained variable filenames to media named in the prototype.
    strings = '\n'.join([html, *(s for _, s in assets.values() if s)])
    for prefix, suffix in sorted(dynamic):
        if '..' in prefix or prefix.startswith('/'):
            raise ValueError('动态路径越界')
        if not prefix and not suffix:
            for name in re.findall(r"""["']([\w/-]+\.[\w]+)["']""", strings):
                if Path(name).suffix.lower() in MEDIA and (root / name).is_file():
                    include(name)
        else:
            for file in sorted(root.glob(prefix + '*' + suffix)):
                if file.is_file() and (file.suffix.lower() in MEDIA or (suffix == '.js' and file.stem in assets)):
                    include(file.relative_to(root).as_posix())

    return html, assets


def export(source, output):
    html, assets = collect(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as out:
        out.write(BOOT)
        for name, (file, text) in assets.items():
            mime = TEXT.get(file.suffix) or mimetypes.guess_type(name)[0] or 'application/octet-stream'
            data = text if text is not None else base64.b64encode(file.read_bytes()).decode('ascii')
            out.write('add(' + literal('./assets/' + name) + ',' + literal(mime) + ',' +
                      literal(data) + ',' + ('true' if text is not None else 'false') + ');\n')
        out.write('const source=' + literal(html) + ';\n' + END)
    print(f'{output}  {len(assets)} 个资源  {output.stat().st_size:,} 字节')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    export(args.source, args.output)
