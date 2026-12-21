# Receta de PyInstaller para el ejecutable de Windows.
# Uso: uv run pyinstaller packaging/atalaya.spec --noconfirm
# Genera dist/Atalaya/ (onedir): arranca más rápido que onefile, no se descomprime
# en %TEMP% en cada arranque y deja las DLL de Qt a la vista, como pide la LGPL.

import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
PACKAGING = ROOT / "packaging"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
    "version"
]

datas = collect_data_files("atalaya")
datas += copy_metadata("atalaya")
datas += copy_metadata("keyring")  # keyring busca sus backends por entry points

hiddenimports = collect_submodules("keyring.backends")

version_file = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo,
        StringFileInfo,
        StringStruct,
        StringTable,
        VarFileInfo,
        VarStruct,
        VSVersionInfo,
    )

    numbers = tuple(int(part) for part in VERSION.split(".")) + (0,)
    version_file = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo(
                [
                    StringTable(
                        "040A04B0",
                        [
                            StringStruct("CompanyName", "JuanmaZh"),
                            StringStruct("FileDescription", "Atalaya"),
                            StringStruct("FileVersion", VERSION),
                            StringStruct("InternalName", "Atalaya"),
                            StringStruct("LegalCopyright", "(c) 2026 Juan Manuel Zafra. MIT"),
                            StringStruct("OriginalFilename", "Atalaya.exe"),
                            StringStruct("ProductName", "Atalaya"),
                            StringStruct("ProductVersion", VERSION),
                        ],
                    )
                ]
            ),
            VarFileInfo([VarStruct("Translation", [0x040A, 1200])]),
        ],
    )

a = Analysis(
    [str(PACKAGING / "launcher.py")],
    pathex=[str(ROOT / "src")],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Atalaya",
    icon=str(ROOT / "src" / "atalaya" / "assets" / "atalaya.ico"),
    version=version_file,
    console=False,
    upx=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="Atalaya",
    upx=False,
)
