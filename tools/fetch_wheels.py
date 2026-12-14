# -*- coding: utf-8 -*-
"""从清华 PyPI 镜像下载指定 wheel 到本地 wheels/ 目录（规避官方 CDN 大文件下载缓慢）。"""
import os
import re
import sys
import time
import urllib.parse
import urllib.request

MIRROR = 'https://pypi.tuna.tsinghua.edu.cn/simple/'
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHEELS = os.path.join(HERE, 'wheels')

WANTED = {
    'PySide6': 'pyside6-6.9.3-cp39-abi3-win_amd64.whl',
    'PySide6-Essentials': 'pyside6_essentials-6.9.3-cp39-abi3-win_amd64.whl',
    'PySide6-Addons': 'pyside6_addons-6.9.3-cp39-abi3-win_amd64.whl',
    'shiboken6': 'shiboken6-6.9.3-cp39-abi3-win_amd64.whl',
    'opencv-python': 'opencv_python-5.1.0.95-cp37-abi3-win_amd64.whl',
    'numpy': 'numpy-2.5.5-cp313-cp313-win_amd64.whl',
    'pyinstaller': 'pyinstaller-6.22.3-py3-none-win_amd64.whl',
    'altgraph': 'altgraph-0.17.5-py2.py3-none-any.whl',
    'packaging': 'packaging-26.4-py3-none-any.whl',
    'pefile': 'pefile-2024.8.26-py3-none-any.whl',
    'pyinstaller-hooks-contrib': 'pyinstaller_hooks_contrib-2026.11-py3-none-any.whl',
    'pywin32-ctypes': 'pywin32_ctypes-0.2.3-py3-none-any.whl',
    'setuptools': 'setuptools-84.2.1-py3-none-any.whl',
}


def fetch(pkg, filename):
    dest = os.path.join(WHEELS, filename)
    if os.path.isfile(dest) and os.path.getsize(dest) > 1024:
        print(f'  已存在 {filename} ({os.path.getsize(dest)/1048576:.1f} MB)')
        return dest
    page = urllib.request.urlopen(MIRROR + pkg + '/', timeout=20).read().decode('utf-8', 'replace')
    hrefs = [u.split('#')[0] for u in re.findall(r'href="([^"]+)"', page)]
    hit = next((u for u in hrefs if u.rsplit('/', 1)[-1] == filename), None)
    if hit is None:
        raise RuntimeError(f'镜像上找不到 {filename}')
    url = urllib.parse.urljoin(MIRROR + pkg + '/', hit)
    print(f'  下载 {filename} ...')
    t = time.time()
    with urllib.request.urlopen(url, timeout=30) as r, open(dest + '.part', 'wb') as f:
        total = int(r.headers.get('Content-Length', 0))
        done = 0
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total and done % (8 * 1024 * 1024) < 262144:
                print(f'    {done/1048576:.1f}/{total/1048576:.1f} MB')
    os.replace(dest + '.part', dest)
    print(f'  完成 {os.path.getsize(dest)/1048576:.1f} MB, {time.time()-t:.1f}s')
    return dest


def main():
    os.makedirs(WHEELS, exist_ok=True)
    for pkg, fn in WANTED.items():
        fetch(pkg, fn)
    print('\n全部 wheel 已就位于', WHEELS)


if __name__ == '__main__':
    main()
