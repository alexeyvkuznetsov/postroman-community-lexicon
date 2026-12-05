"""Publish a complete notebook run to its stable local directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

from filelock import FileLock


class ResultOutput:
    def __init__(self, destination):
        self.destination = Path(destination)
        parent = self.destination.parent
        parent.mkdir(parents=True, exist_ok=True)
        self.previous = parent / f".{self.destination.name}.previous"
        self.lock = FileLock(parent / f".{self.destination.name}.lock")
        with self.lock:
            self._recover()
        self._temporary = TemporaryDirectory(prefix=f".{self.destination.name}-", dir=parent)
        self.path = Path(self._temporary.name)

    def _recover(self):
        # If publication was interrupted between the two renames, restore the last run.
        if self.previous.exists():
            if self.destination.exists():
                shutil.rmtree(self.previous)
            else:
                self.previous.rename(self.destination)

    def publish(self, *, archive=False, archive_source=None):
        if archive:
            source = self.path if archive_source is None else archive_source
            files = sorted(p for p in source.rglob("*") if p.is_file())
            with ZipFile(self.path / f"{self.destination.name}.zip", "w", ZIP_DEFLATED) as output:
                for file in files:
                    output.write(file, file.relative_to(source))

        with self.lock:
            self._recover()
            if self.destination.exists():
                self.destination.rename(self.previous)
            try:
                self.path.rename(self.destination)
            except OSError:
                self._recover()
                raise
            if self.previous.exists():
                shutil.rmtree(self.previous)
        self._temporary.cleanup()
        return self.destination
