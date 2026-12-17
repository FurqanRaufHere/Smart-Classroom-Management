# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec: build ONLY the controller as a single Windows .exe.
# (The detection API stays as `python main.py` because bundling PyTorch
#  would make a huge, slow executable.)
#
# Build it with one command from the project root:
#       pyinstaller SmartClassroom.spec --noconfirm --clean
# or just run  build.bat
#
# Result:  dist\SmartClassroom.exe
#
# config.json is NOT bundled: the .exe reads it from the folder it sits in,
# and writes its database to a logs\ folder next to itself. So you can edit
# config.json after building without rebuilding.

block_cipher = None

a = Analysis(
    ['controller/main.py'],
    pathex=['controller'],          # so config.py, decision.py, etc. are found
    binaries=[],
    datas=[],
    hiddenimports=['serial.tools.list_ports'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # The controller does not use these; excluding them keeps the .exe small
    # and makes sure PyTorch never gets pulled in.
    excludes=[
        'torch', 'torchvision', 'ultralytics', 'tensorflow',
        'matplotlib', 'pandas', 'streamlit', 'plotly', 'scipy',
        'PyQt5', 'PySide2', 'IPython',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='SmartClassroom',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,            # keep the console window so you can read the logs
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
