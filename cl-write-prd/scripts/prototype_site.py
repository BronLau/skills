"""Prepare the two public 万镜台 AI prototypes or compare them with their live copies.

No credentials, Git writes, or deployment. Use the Sites plugin for publication.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import unquote

from standalone import collect


PROJECT_ID = 'appgprj_6b33504980a88191a2aa0db3d8c63f4d'
PAGES = {'index.html': 'mobgi_ai.html', 'admin.html': 'template-management.html'}
LIMIT = 25 * 1024 * 1024
MARKER = re.compile(rb'<meta name="wjt-prototype" content="(index|admin)\.html:([a-f0-9]{64})">')


def inputs(root):
    root = root.resolve()
    branch = subprocess.check_output(['git', '-C', root, 'branch', '--show-current'], text=True)
    if branch.strip() != 'feat/prototype':
        raise ValueError('请使用 feat/prototype 分支的本地原型')
    files = {}
    for target, name in PAGES.items():
        page = root / name
        if page.is_symlink() or not page.is_file():
            raise ValueError(f'原型入口缺失或为软链接 {page}')
        files[target] = page
        _, assets = collect(page)
        for key, (path, _) in assets.items():
            # These generated JS copies are only requested by file:// download handlers.
            if key.startswith('material-downloads/'):
                continue
            rel = Path('assets') / unquote(key)
            if root / rel != path or path.relative_to(root).parts[0] != 'assets':
                raise ValueError(f'异常资源路径 {rel}')
            files[rel.as_posix()] = path
    return files


def revision(files):
    digest = sha256(b'wanjingtai-sites-v1')
    for name, path in sorted(files.items()):
        digest.update(name.encode() + b'\0' + sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def render_page(src, target, version):
    html = src.read_text(encoding='utf-8')
    html = re.sub(r'<!--\s*source-sync-branch:.*?-->', '', html, count=1, flags=re.S)
    tags = (f'<meta name="wjt-prototype" content="{target}:{version}">\n'
            '<meta name="robots" content="noindex,nofollow">\n'
            '<meta name="referrer" content="no-referrer">\n')
    if '<head>' not in html[:1024]:
        raise ValueError(f'检查页面 head 标签 {src}')
    return html.replace('<head>', '<head>\n' + tags, 1)


def build(checkout, files, version):
    config = json.loads((checkout / '.openai/hosting.json').read_text())
    if config.get('project_id') != PROJECT_ID or config.get('static', {}).get('directory') != 'dist':
        raise ValueError('必须在对应站点的独立静态源码目录内生成')
    dist = checkout / 'dist'
    if dist.is_symlink() or (dist.exists() and not dist.is_dir()):
        raise ValueError('dist 不是普通目录')
    if dist.exists() and any(dist.iterdir()):
        for name in PAGES:
            if not MARKER.search((dist / name).read_bytes()[:2048]):
                raise ValueError(f'保留未识别的已有站点文件 {dist / name}')
    with tempfile.TemporaryDirectory(dir=checkout) as temp:
        stage = Path(temp) / 'dist'
        for name, src in files.items():
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if name in PAGES:
                dest.write_text(render_page(src, name, version), encoding='utf-8')
            elif src.suffix == '.mp4' and src.stat().st_size > LIMIT:
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', src, '-map', '0:v:0',
                                '-map', '0:a?', '-c:v', 'libx264', '-preset', 'fast', '-crf', '22',
                                '-maxrate', '3000k', '-bufsize', '6000k', '-c:a', 'copy',
                                '-movflags', '+faststart', dest], check=True)
            else:
                shutil.copyfile(src, dest)
            if not 0 < dest.stat().st_size <= LIMIT:
                raise ValueError(f'发布文件为空或超过 25 MiB {name}')
        if revision(files) != version:
            raise ValueError('生成期间原型发生变化，请重新检查')
        if dist.exists():
            dist.rename(Path(temp) / 'previous')
        try:
            stage.rename(dist)
        except OSError:
            if (Path(temp) / 'previous').exists():
                (Path(temp) / 'previous').rename(dist)
            raise


def live_version(base, target, version):
    route = '' if target == 'index.html' else Path(target).stem
    url = f"{base.rstrip('/')}/{route}?check={version[:16]}"
    body = subprocess.check_output(['curl', '-q', '-fsSL', '--proto', '=https', '--max-time',
                                    '60', '--compressed', '-H', 'Cache-Control: no-cache', url])
    match = MARKER.search(body[:8192])
    if not match or match[1].decode() + '.html' != target:
        raise ValueError(f'无法匿名核实原型入口 {url}')
    return match[2].decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prototype', type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--build', type=Path, metavar='SITE_CHECKOUT')
    action.add_argument('--check', metavar='LIVE_HTTPS_URL')
    args = parser.parse_args()
    files = inputs(args.prototype)
    version = revision(files)
    result = dict(project_id=PROJECT_ID, revision=version, files=len(files), status='local')
    if args.build:
        build(args.build.resolve(), files, version)
        result['status'] = 'built'
    elif args.check:
        live = {name: live_version(args.check, name, version) for name in PAGES}
        result.update(live=live, status='current' if set(live.values()) == {version} else 'changed')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
