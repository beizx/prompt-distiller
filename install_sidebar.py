"""Install the optional Codex++ companion without editing unrelated extension preferences."""
import argparse
import json
import os
import re
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from uuid import uuid4

def has_core():
    cache = Path(os.getenv('CODEX_HOME') or Path.home()/'.codex') / 'plugins/cache/distiller-local/prompt-distiller'
    for candidate in cache.glob('*'):
        if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', candidate.name) or candidate.is_symlink():
            continue
        try:
            meta = json.loads((candidate/'.codex-plugin/plugin.json').read_bytes())
        except (OSError, ValueError):
            continue
        if (isinstance(meta,dict) and meta.get('name') == 'prompt-distiller'
                and meta.get('version') == candidate.name and not (candidate/'core').is_symlink()
                and all((candidate/'core'/f).is_file() and not (candidate/'core'/f).is_symlink()
                        for f in ('pd.py','book.py'))):
            return True
    return False


def install(update_existing=False):
    root = Path(os.environ['APPDATA']) / 'Codex++'
    config = root / 'user_scripts.json'
    source = Path(__file__).resolve().parent / 'codexpp'
    dest = root/'user_scripts/prompt-distiller'
    if update_existing and not (dest/'codexpp.json').is_file():
        return
    if not has_core():
        raise SystemExit('请先安装或修复 Codex 提示词蒸馏器核心')
    if not config.is_file() or not (root/'user_scripts').is_dir():
        raise SystemExit('请先打开一次 Codex++ 的拓展管理页')
    original = config.read_bytes()
    settings = json.loads(original)
    if update_existing:
        current = json.loads((dest/'codexpp.json').read_bytes())
        incoming = json.loads((source/'codexpp.json').read_bytes())
        if current.get('id') != incoming['id']:
            return
        if tuple(map(int,current['version'].split('.'))) >= tuple(map(int,incoming['version'].split('.'))):
            return
    elif settings.get('enabled') is not True:
        raise SystemExit('Codex++ 拓展总开关已关闭，请先在管理器中启用')
    else:
        settings.setdefault('scripts',{})['user:prompt-distiller'] = True
    backup = root/('prompt-distiller-backup-'+uuid4().hex[:10])
    if dest.exists() and json.loads((dest/'codexpp.json').read_bytes()).get('id') != 'prompt-distiller':
        raise SystemExit('安装路径中已有其他拓展')
    with TemporaryDirectory(dir=root) as temp:
        staged = Path(temp)/'prompt-distiller'
        copytree(source,staged)
        update = Path(temp)/'updated.json'
        update.write_text(json.dumps(settings,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        if dest.exists():
            dest.rename(backup)
        try:
            staged.rename(dest)
            if original != config.read_bytes():
                raise RuntimeError('Codex++ 配置已变动，取消安装，请重试')
            if settings != json.loads(original):
                update.replace(config)
        except Exception:
            if not staged.exists():
                dest.rename(staged)
            if backup.exists():
                backup.rename(dest)
            raise
    print('已更新侧栏，保留原开关状态' if update_existing else '已安装并启用', dest)
    if backup.exists():
        print('原版本备份', backup)
    print('在 Codex++ 管理页点「热重载拓展」加载当前版本。')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--update-existing', action='store_true')
    install(parser.parse_args().update_existing)
