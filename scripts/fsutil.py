"""Small filesystem helpers shared by the workflow scripts."""
from pathlib import Path
import time


def replace_with_retry(tmp, path, attempts=8):
    """Replace a file, retrying Windows sharing violations (antivirus/indexer).

    os.replace raises PermissionError when another process briefly holds the
    target. Retrying keeps the write atomic in practice; the final fallback
    writes in place so a lock never loses the state file.
    """
    tmp, path = Path(tmp), Path(path)
    for index in range(attempts):
        try:
            tmp.replace(path)
            return path
        except PermissionError:
            time.sleep(0.05 * (index + 1))
    path.write_text(tmp.read_text(encoding="utf-8"), encoding="utf-8")
    try:
        tmp.unlink()
    except OSError:
        pass
    return path
