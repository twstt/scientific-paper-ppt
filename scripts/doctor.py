"""Check a new machine's local setup without installing or contacting anything."""
import argparse
import importlib.util
import os
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parent.parent

def resolve_config():
    base = Path(os.environ.get("PPT_DESIGNER_HOME") or (HOME / "ppt-designer" if (HOME / "ppt-designer").is_dir() else HOME.parent / "private-addons" / "ppt-designer")).expanduser()
    return (Path(os.environ.get("SCIENTIFIC_PPT_SVG_LIBRARY") or base / "assets" / "版式_已返工").expanduser(),
            Path(os.environ.get("SCIENTIFIC_PPT_PPTMASTER_SCRIPTS") or base / "vendor" / "ppt-master" / "scripts").expanduser())

def office_registered():
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"PowerPoint.Application\CLSID"):
            return True
    except OSError:
        return False

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--strict", action="store_true", help="return 1 if full workflow dependencies are missing")
    args = p.parse_args(argv)
    library, master = resolve_config()
    checks = {"Python 3.11+": sys.version_info >= (3, 11)}
    for name in ("pymupdf", "PIL", "pptx", "playwright", "flask"):
        checks[name] = importlib.util.find_spec(name) is not None
    checks["SVG library has an SVG"] = library.is_dir() and next(library.rglob("*.svg"), None) is not None
    checks["PPT Master scripts"] = all((master / f).is_file() for f in ("confirm_ui/server.py", "spec_review/server.py", "compact_svg_styles.py", "svg_quality_checker.py", "svg_to_pptx.py"))
    checks["Nature visual audit"] = (HOME / "modules/nature-visual/upstream/audit_pptx_quality.py").is_file()
    checks["PowerPoint desktop registered"] = office_registered()
    if sys.platform == "win32":
        roots = [os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")]
        checks["Microsoft Edge installed"] = any((Path(r) / "Microsoft/Edge/Application/msedge.exe").is_file() for r in roots if r)
    for key, ok in checks.items():
        print(f"{'OK' if ok else 'MISSING'}  {key}")
    print("This is a dependency check, not a PowerPoint rendering test.")
    return int(args.strict and not all(checks.values()))

if __name__ == "__main__":
    sys.exit(main())
