"""Verify the frozen article data, including manifests written on Windows."""
import hashlib
import json
from pathlib import Path, PureWindowsPath


def verify(directory, field):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8-sig"))
    expected = {PureWindowsPath(name).as_posix(): digest for name, digest in manifest[field].items()}
    actual = {file.relative_to(directory).as_posix() for file in directory.rglob("*") if file.is_file()}
    actual.remove("manifest.json")
    problems = []
    for name in sorted(expected.keys() - actual):
        problems.append(f"Отсутствует {directory.name}/{name}")
    for name in sorted(actual - expected.keys()):
        problems.append(f"Вне манифеста {directory.name}/{name}")
    for name in sorted(actual & expected.keys()):
        with (directory / name).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != expected[name]:
            problems.append(f"SHA-256 отличается: {directory.name}/{name}")
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"{directory.name}: {len(actual)} файлов, SHA-256 совпадают")
    return len(actual)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "results"
    total = sum(verify(root / stage, key) for stage, key in [
        ("01_main_analysis", "outputs"),
        ("02_robustness", "outputs"),
        ("03_historical_contexts", "files"),
    ])
    print(f"Всего проверено файлов: {total}")
