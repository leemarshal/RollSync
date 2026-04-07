# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for RollSync macOS .app bundle."""

import sys
from pathlib import Path

block_cipher = None
script_dir = Path(SPECPATH)

a = Analysis(
    [str(script_dir / "rollsync_app.py")],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        "tkinter",
        "tkinter.ttk",
        "tkinter.filedialog",
        "tkinter.messagebox",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "numpy", "pandas", "PIL", "scipy", "pytest"],
    noarchive=False,
    cipher=block_cipher,
)

pyz = PYZ(a.pure, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RollSync",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=True,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="RollSync",
)

app = BUNDLE(
    coll,
    name="RollSync.app",
    icon=None,
    bundle_identifier="com.rollsync.app",
    info_plist={
        "CFBundleDisplayName": "RollSync",
        "CFBundleName": "RollSync",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "11.0",
        "NSRequiresAquaSystemAppearance": False,  # supports dark mode
    },
)
