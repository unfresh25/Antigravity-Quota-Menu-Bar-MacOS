# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['menubar_app.py'],
    pathex=[],
    binaries=[],
    datas=[('check_quota.py', '.'), ('icon.png', '.')],
    hiddenimports=['check_quota'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Antigravity Quota',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch='arm64',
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
    name='Antigravity Quota',
)

app = BUNDLE(
    coll,
    name='Antigravity Quota.app',
    icon='icon.png',
    bundle_identifier='com.antigravity.quota',
    info_plist={
        'CFBundleName': 'Antigravity Quota',
        'CFBundleDisplayName': 'Antigravity Quota Monitor',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'LSUIElement': True, 
        'NSHumanReadableCopyright': '© 2026 Antigravity Quota Monitor',
    },
)
