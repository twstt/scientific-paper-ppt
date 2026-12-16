"""Check a new machine's local setup without installing or contacting anything."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parent.parent


def resolve_paths():
    """Resolve the dependencies this skill actually uses, and the Python that runs them."""
    base = Path(os.environ.get("PPT_DESIGNER_HOME") or (HOME / "ppt-designer" if (HOME / "ppt-designer").is_dir() else HOME.parent / "private-addons" / "ppt-designer")).expanduser()
    library = Path(os.environ.get("SCIENTIFIC_PPT_SVG_LIBRARY") or base / "assets" / "版式_已返工").expanduser()
    master = Path(os.environ.get("SCIENTIFIC_PPT_PPTMASTER_SCRIPTS") or base / "vendor" / "ppt-master" / "scripts").expanduser()
    venv = HOME / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return {
        "skill_home": HOME,
        "ppt_designer_home": base,
        "svg_library": library,
        "ppt_master_scripts": master,
        "python": venv if venv.is_file() else Path(sys.executable),
        "nature_audit": HOME / "modules/nature-visual/upstream/audit_pptx_quality.py",
    }


def resolve_config():
    paths = resolve_paths()
    return paths["svg_library"], paths["ppt_master_scripts"]


def office_registered():
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"PowerPoint.Application\CLSID"):
            return True
    except OSError:
        return False


def edge_installed():
    if sys.platform != "win32":
        return False
    roots = [os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")]
    return any((Path(r) / "Microsoft/Edge/Application/msedge.exe").is_file() for r in roots if r)


def checks():
    paths = resolve_paths()
    library, master = paths["svg_library"], paths["ppt_master_scripts"]
    result = {"Python 3.11+": sys.version_info >= (3, 11)}
    for name in ("pymupdf", "PIL", "pptx", "playwright", "flask"):
        result[name] = importlib.util.find_spec(name) is not None
    result["SVG library has an SVG"] = library.is_dir() and next(library.rglob("*.svg"), None) is not None
    result["PPT Master scripts"] = all((master / f).is_file() for f in (
        "confirm_ui/server.py", "spec_review/server.py", "compact_svg_styles.py",
        "svg_quality_checker.py", "svg_to_pptx.py"))
    result["Nature visual audit"] = paths["nature_audit"].is_file()
    result["PowerPoint desktop registered"] = office_registered()
    if sys.platform == "win32":
        result["Microsoft Edge installed"] = edge_installed()
    return result


def payload():
    paths = resolve_paths()
    state = checks()
    channel = "dsh" if os.environ.get("DSH_SESSION_ID") else "plain"
    svg_count = len(list(paths["svg_library"].rglob("*.svg"))) if paths["svg_library"].is_dir() else 0
    return {
        "channel": channel,
        "ok": all(state.values()),
        "checks": state,
        "paths": {k: str(v) for k, v in paths.items()},
        "svg_count": svg_count,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="return 1 if full workflow dependencies are missing")
    parser.add_argument("--json", action="store_true", help="machine-readable output for scripts")
    args = parser.parse_args(argv)
    data = payload()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return int(bool(args.strict and not data["ok"]))
    for key, ok in data["checks"].items():
        print(f"{'OK' if ok else 'MISSING'}  {key}")
    print(f"channel: {data['channel']}    SVG library files: {data['svg_count']}")
    for key, value in data["paths"].items():
        print(f"path.{key}: {value}")
    print("This is a dependency check, not a PowerPoint rendering test.")
    return int(bool(args.strict and not data["ok"]))


if __name__ == "__main__":
    sys.exit(main())
