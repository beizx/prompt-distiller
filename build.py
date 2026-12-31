import json
import hashlib
import tarfile
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'dist'
OUT.mkdir(exist_ok=True)
core=ROOT/'plugins/prompt-distiller/core'
dsh=ROOT/'dsh'
version=json.loads((dsh/'package.json').read_text('utf8'))['version']
bundle=OUT/f'dsh-prompt-distiller-{version}.tgz'
for manifest in (dsh/'dsh.plugin.json',ROOT/'codexpp/codexpp.json',core.parent/'.codex-plugin/plugin.json'):
    if json.loads(manifest.read_text('utf8'))['version']!=version:
        raise ValueError(f'{manifest.name} must match dsh/package.json ({version})')
if bundle.name not in (ROOT/'install.ps1').read_text('utf8'):
    raise ValueError(f'install.ps1 must reference {bundle.name}')
members={}
for folder,pattern,prefix in ((dsh,'*','package/'),(core,'*.py*','package/core/')):
    for p in sorted(folder.glob(pattern)):
        if p.is_file() and p.suffix in ('.py','.pyw','.js','.json','.yml'):
            members[prefix+p.name]=p

# pnpm locks the exact archive bytes. Repacking unchanged files breaks its checksum.
def matches_bundle():
    if not bundle.is_file():
        return False
    with tarfile.open(bundle,'r:gz') as tar:
        return (sorted(tar.getnames())==sorted(members) and
                all(m.isfile() and tar.extractfile(m).read()==members[m.name].read_bytes() for m in tar))

if not matches_bundle():
    with tarfile.open(bundle,'w:gz',format=tarfile.USTAR_FORMAT) as tar:
        for name,p in members.items():
            tar.add(p,name)
with zipfile.ZipFile(OUT/'Prompt-Distiller-Windows.zip','w',zipfile.ZIP_DEFLATED) as z:
    for folder in (ROOT/'.agents',ROOT/'plugins',ROOT/'codexpp'):
        for p in folder.rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                z.write(p,p.relative_to(ROOT))
    for p in (bundle,ROOT/'README.md',ROOT/'USAGE.md',ROOT/'CHANGELOG.md',ROOT/'install.ps1',ROOT/'install_sidebar.py',ROOT/'Settings.cmd',ROOT/'示例小说.txt'):
        z.write(p,p.relative_to(ROOT))
archive=OUT/'Prompt-Distiller-Windows.zip'
digest=hashlib.sha256(archive.read_bytes()).hexdigest()
(OUT/'SHA256SUMS.txt').write_text(f'{digest}  {archive.name}\n', encoding='ascii')
print(bundle, archive, digest)
