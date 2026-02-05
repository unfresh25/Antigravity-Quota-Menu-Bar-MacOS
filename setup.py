"""
py2app setup script for Antigravity Quota Menu Bar App
"""

from setuptools import setup

APP = ['menubar_app.py']
DATA_FILES = ['check_quota.py', 'icon.png']
OPTIONS = {
    'argv_emulation': False,
    'iconfile': None,
    'plist': {
        'CFBundleName': 'Antigravity Quota',
        'CFBundleDisplayName': 'Antigravity Quota Monitor',
        'CFBundleIdentifier': 'com.antigravity.quota',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'LSUIElement': True,
        'NSHumanReadableCopyright': '© 2026 Antigravity Quota Monitor'
    },
    'packages': ['rumps'],
    'includes': ['check_quota'],
    'excludes': ['setuptools', 'wheel', 'pip'],
}

setup(
    name='Antigravity Quota',
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
