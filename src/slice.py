"""Export an editable project temporarily for local Bambu Studio path checks."""

import json
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

DEFAULT_STUDIO = Path("C:/Program Files/Bambu Studio/bambu-studio.exe")


@contextmanager
def temporary_slice(project, executable=DEFAULT_STUDIO):
    """Provide Studio's complete native export only for the duration of validation."""
    if not executable.is_file():
        raise FileNotFoundError("Pass --studio with the path to the Bambu Studio executable.")
    with TemporaryDirectory(prefix="forma-check-") as tmp:
        folder = Path(tmp)
        target = folder / "verification.gcode.3mf"
        cmd = [
            str(executable.resolve()),
            "--arrange",
            "0",
            "--slice",
            "0",
            "--min-save",
            "--export-3mf",
            target.name,
            str(project.resolve()),
        ]
        print("Slicing all 12 plates in a temporary directory...", flush=True)
        result = subprocess.run(
            cmd,
            cwd=folder,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        report_file = folder / "result.json"
        if result.returncode or not report_file.is_file() or not target.is_file():
            detail = result.stdout[-2000:].decode(errors="replace")
            raise RuntimeError(f"Bambu Studio export failed (exit {result.returncode}). {detail}")
        report = json.loads(report_file.read_bytes())
        rows = report["sliced_plates"]
        if report["return_code"] or sorted(row["id"] for row in rows) != list(range(1, 13)):
            raise RuntimeError("Expected a complete twelve-plate Bambu Studio export.")
        for row in rows:
            if row.get("warning_message"):
                raise RuntimeError(f"Plate {row['id']} reported {row['warning_message']}")
        yield target
