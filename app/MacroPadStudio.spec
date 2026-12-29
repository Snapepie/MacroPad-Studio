# -*- mode: python ; coding: utf-8 -*-
# Build from the repository root: python -m PyInstaller app/MacroPadStudio.spec

a = Analysis(['macropad_studio.py'], pathex=[SPECPATH])
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='MacroPadStudio',
    console=False,
    icon='macropad.ico',
)
