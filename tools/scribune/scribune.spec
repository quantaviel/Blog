# Build with: pyinstaller --clean --noconfirm scribune.spec
from pathlib import Path
root = Path(SPECPATH)
a = Analysis([str(root / 'scribune.py')], pathex=[str(root)])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='scribune', console=True)
