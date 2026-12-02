"""Build helpers for the packaged app (used by .github/workflows/release.yml, not by the app itself).

    python tools/build_meta.py version-file   writes build/version_info.txt (exe properties: name, version)
    python tools/build_meta.py icon           writes build/icon.ico from assets/icon.ico or assets/icon.png,
                                              prints its path, or prints nothing when there's no icon
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fmlib import APP_NAME, AUTHOR, __version__  # noqa: E402

BUILD = os.path.join(ROOT, "build")


def version_file() -> str:
    nums = (__version__.split(".") + ["0", "0", "0"])[:3] + ["0"]
    tup = ", ".join(n if n.isdigit() else "0" for n in nums)
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{AUTHOR}'),
      StringStruct('FileDescription', "{APP_NAME}"),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', 'LeagueBuilder'),
      StringStruct('OriginalFilename', 'LeagueBuilder.exe'),
      StringStruct('ProductName', "{APP_NAME}"),
      StringStruct('ProductVersion', '{__version__}'),
      StringStruct('LegalCopyright', 'GPL-3.0')])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""
    os.makedirs(BUILD, exist_ok=True)
    path = os.path.join(BUILD, "version_info.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def icon() -> str:
    ico = os.path.join(ROOT, "assets", "icon.ico")
    if os.path.isfile(ico):
        return ico
    png = os.path.join(ROOT, "assets", "icon.png")
    if not os.path.isfile(png):
        return ""
    from PIL import Image                     # only on the build machine
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(BUILD, "icon.ico")
    Image.open(png).convert("RGBA").save(out, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "version-file":
        print(version_file())
    elif what == "icon":
        print(icon())
    else:
        print(__doc__)
