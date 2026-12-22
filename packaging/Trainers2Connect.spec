# -*- mode: python ; coding: utf-8 -*-
# Budowanie: packaging\build.ps1  (albo: python -m PyInstaller packaging\Trainers2Connect.spec)
import os
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules, copy_metadata

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = [(os.path.join(ROOT, "packaging", "app.ico"), "packaging")]
binaries = []
hiddenimports = collect_submodules(
    "garminconnect",
    filter=lambda n: not n.startswith(("garminconnect.workout", "garminconnect.typed")),
)
for pkg in ("sv_ttk", "curl_cffi", "ua_generator", "webview", "clr_loader", "pythonnet"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
hiddenimports += collect_submodules("pystray") + ["PIL.Image", "PIL.IcoImagePlugin", "PIL.PngImagePlugin"]
datas += collect_data_files("certifi")
datas += collect_data_files("tzdata")
# teksty licencji dołączonych bibliotek (*.dist-info) — wymagane przy rozpowszechnianiu, np. pystray na LGPLv3
for pkg in ("garminconnect", "sv-ttk", "requests", "pystray", "Pillow", "pywebview", "certifi", "tzdata"):
    datas += copy_metadata(pkg, recursive=True)

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["fitparse", "numpy", "pandas", "matplotlib", "IPython", "pytest",
              "pydantic", "garmin_fit_sdk", "PyInstaller"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Trainers2Connect",
    icon=os.path.join(ROOT, "packaging", "app.ico"),
    version=os.path.join(ROOT, "packaging", "version_info.txt"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Trainers2Connect", upx=False)
