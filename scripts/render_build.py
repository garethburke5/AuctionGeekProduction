"""Prepare the disposable Render checkout before its build is packaged.

The repository retains all captured evidence. Only Render's temporary clone is
trimmed: Git's object database and raw collector source captures are not read by
the private API. Keep canonical snapshots, history databases and observations.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys

RENDER_CHECKOUT = Path('/opt/render/project/src')
BUILD_ONLY_PATHS = ('.git', 'data/auction_history/sources')
REQUIRED_FILES = (
    'web_platform/requirements.txt', 'web_platform/app.py',
    'data/properties.json', 'data/property_history.json',
    'data/auction_history/progress.json',
    'data/auction_history/auction_history.sqlite.gz',
)


# Immutable public baseline; data is hydrated only into the disposable build.
BASELINE = 'https://raw.githubusercontent.com/garethburke5/Commercial-Auction-Sniper/5dd8f8ee3950973f47d8cc944d7e08f2f15aeb36/'
DATA_BLOBS = {
    'data/properties.json': '711a0eef935aeb265923854d251ad3fa0ca44b6d',
    'data/property_history.json': '74e7eddd718ab3893d3b4d20c04faff49836b680',
    'data/auction_history/progress.json': '36c9f914a022573245d8088c0c628e9900ddba7c',
    'data/auction_history/auction_history.sqlite.gz': '2e0f726b91c216b00db6fce8c13d6d31d2ab9927',
}

def hydrate_baseline(root):
    for name, expected in DATA_BLOBS.items():
        path = root / name
        if path.is_file():
            continue
        if path.is_symlink() or path.resolve() != path:
            raise RuntimeError(f'Refusing linked data path: {name}')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + '.download')
        try:
            subprocess.run(['curl', '--fail', '--location', '--retry', '3', '--max-time', '300', BASELINE + name, '-o', str(temporary)], check=True)
            actual = subprocess.check_output(['git', 'hash-object', str(temporary)], cwd=root, text=True).strip()
            if actual != expected:
                raise RuntimeError(f'Baseline integrity mismatch: {name}')
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        print(f'Hydrated verified baseline: {name}', flush=True)


def prepare_checkout(root, environ):
    root = Path(root)
    if environ.get('RENDER') != 'true' or root != RENDER_CHECKOUT or root.resolve() != root:
        raise RuntimeError('Build cleanup is restricted to the disposable Render checkout')
    for name in REQUIRED_FILES:
        path = root / name
        if not path.is_file() or path.resolve() != path:
            raise RuntimeError(f'Required runtime file is missing or linked: {name}')
    # Validate the entire removal list before touching anything. Never follow a
    # symlink to a shared checkout, mounted corpus or customer storage directory.
    targets = []
    for name in BUILD_ONLY_PATHS:
        path = root / name
        if path.is_symlink() or path.resolve() != path:
            raise RuntimeError(f'Refusing linked build-only path: {name}')
        if path.exists():
            if not path.is_dir():
                raise RuntimeError(f'Expected a disposable directory: {name}')
            targets.append((name, path))
    for name, path in targets:
        shutil.rmtree(path)
        print(f'Removed build-only checkout copy: {name}', flush=True)
    print('Canonical property/history files retained', flush=True)


def main():
    root = Path(__file__).resolve().parents[1]
    if os.environ.get('RENDER') != 'true' or root != RENDER_CHECKOUT or root.resolve() != root:
        raise RuntimeError('Baseline hydration is restricted to the disposable Render checkout')
    hydrate_baseline(root)
    prepare_checkout(root, os.environ)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-cache-dir',
                    '-r', 'web_platform/requirements.txt'], cwd=root, check=True)


if __name__ == '__main__':
    main()
