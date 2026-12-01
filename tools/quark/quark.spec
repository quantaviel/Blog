# Build with: pyinstaller --clean --noconfirm quark.spec
from pathlib import Path
root = Path(SPECPATH)
a = Analysis([str(root / 'quark.py')], pathex=[str(root)])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='quark', console=True)
