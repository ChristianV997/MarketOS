"""Local-only canonical event repository foundation; adapters make no network calls."""
from __future__ import annotations
import json
import os
import re
import stat
import sys
import threading
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Iterator, Protocol, Sequence
from backend.contracts.events import Event

@dataclass(frozen=True)
class AppendResult:
    event_id: str; appended: bool; idempotent: bool = False

class EventRepository(Protocol):
    def append(self, event: Event) -> AppendResult: ...
    def append_many(self, events: Sequence[Event]) -> list[AppendResult]: ...
    def get(self, event_id: str) -> Event | None: ...
    def stream(self, event_type: str | None = None, aggregate_id: str | None = None, limit: int | None = None) -> Iterator[Event]: ...
    def replay(self, since: float | None = None, until: float | None = None, **filters) -> list[Event]: ...
    def tail(self, n: int = 100, event_type: str | None = None) -> list[Event]: ...

class InMemoryEventRepository:
    """Test/golden-fixture repository with idempotency by event id."""
    def __init__(self): self._events: list[Event]=[];self._by_id:dict[str,Event]={};self._lock=threading.Lock()
    def append(self,event:Event)->AppendResult:
        with self._lock:
            if event.event_id in self._by_id:return AppendResult(event.event_id,False,True)
            self._events.append(event);self._by_id[event.event_id]=event;return AppendResult(event.event_id,True)
    def append_many(self,events:Sequence[Event])->list[AppendResult]: return [self.append(event) for event in events]
    def get(self,event_id:str)->Event|None:return self._by_id.get(event_id)
    def stream(self,event_type=None,aggregate_id=None,limit=None)->Iterator[Event]:
        rows=[x for x in self._events if (event_type is None or x.event_type==event_type) and (aggregate_id is None or x.aggregate_id==aggregate_id)]
        yield from rows[:limit] if limit is not None else rows
    def replay(self,since=None,until=None,**filters)->list[Event]: return [x for x in self.stream(**filters) if (since is None or x.occurred_at>=since) and (until is None or x.occurred_at<=until)]
    def tail(self,n=100,event_type=None)->list[Event]: return list(self.stream(event_type=event_type))[-max(0,n):]

class JsonlEventRepository(InMemoryEventRepository):
    """Canonical JSONL adapter. Invalid/torn lines are skipped on load."""
    def __init__(self,path:str|Path):
        super().__init__();self.path=self._local_path(path);self._unusable=False;self._load()

    @staticmethod
    def _local_path(path: str | Path) -> Path:
        """Reject URI, UNC/device, remote drive and redirected paths before I/O."""
        raw = os.fspath(path)
        win = PureWindowsPath(raw)
        if (not raw or "://" in raw or raw.startswith(("\\\\", "//"))
                or (re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", raw)
                    and not re.match(r"^[A-Za-z]:[\\/]", raw))
                or ".." in win.parts or (win.drive and not win.root)):
            raise ValueError("jsonl_path_not_local")
        target = Path(os.path.abspath(raw))
        if os.name == "nt":
            import ctypes
            # DRIVE_FIXED, DRIVE_REMOVABLE and DRIVE_RAMDISK only.
            get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
            get_drive_type.argtypes = [ctypes.c_wchar_p]
            get_drive_type.restype = ctypes.c_uint
            drive_type = get_drive_type(str(target.anchor))
            if drive_type not in (2, 3, 6):
                raise ValueError("jsonl_path_not_local")
        elif sys.platform == "linux":
            JsonlEventRepository._check_linux_mount(target)
        else:
            # No portable way to establish that an arbitrary mount is local.
            raise ValueError("jsonl_path_not_local")
        # Check ancestors from the root down, without following links or
        # Windows junctions. A missing suffix is allowed for a new file.
        for part in (*reversed(target.parents), target):
            try:
                info = part.lstat()
            except FileNotFoundError:
                break
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("jsonl_path_not_local")
            if part == target and not stat.S_ISREG(info.st_mode):
                raise ValueError("jsonl_path_not_local")
        return target

    @staticmethod
    def _check_linux_mount(target: Path) -> None:
        # Check the most specific mount before touching the target. Unknown
        # filesystems (including network/FUSE mounts) fail closed.
        local_types = {"ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "ramfs",
                       "overlay", "zfs", "f2fs", "vfat", "exfat", "ntfs", "ntfs3"}
        try:
            lines = Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines()
            matches = []
            for line in lines:
                left, separator, right = line.partition(" - ")
                fields, tail = left.split(), right.split()
                if not separator or len(fields) < 5 or not tail:
                    continue
                mount = Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), fields[4]))
                if mount == target or mount in target.parents:
                    matches.append((len(mount.parts), tail[0]))
            depth = max(size for size, _ in matches)
            if any(kind not in local_types for size, kind in matches if size == depth):
                raise ValueError("jsonl_path_not_local")
        except (OSError, UnicodeError, ValueError):
            raise ValueError("jsonl_path_not_local") from None
    def _load(self):
        try:
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:InMemoryEventRepository.append(self, Event.from_dict(json.loads(line)))
                except Exception:continue
        except FileNotFoundError:pass
    def append(self,event:Event)->AppendResult:
        with self._lock:
            if self._unusable:
                raise OSError("jsonl_repository_unusable")
            self._local_path(self.path)
            if event.event_id in self._by_id:
                return AppendResult(event.event_id,False,True)
            data = (event.canonical_json()+"\n").encode("utf-8")
            self.path.parent.mkdir(parents=True,exist_ok=True)
            self._local_path(self.path)
            # Publish to the in-memory index only after the durable write.
            # Roll back a partial append on failure; if that fails, never
            # issue further receipts from this instance.
            write_started = False
            rolled_back = False
            try:
                with self.path.open("a+b") as handle:
                    handle.seek(0, os.SEEK_END)
                    start = handle.tell()
                    if start:
                        handle.seek(-1, os.SEEK_END)
                        if handle.read(1) != b"\n":
                            raise OSError("jsonl_incomplete_tail")
                        handle.seek(0, os.SEEK_END)
                    try:
                        write_started = True
                        if handle.write(data) != len(data):
                            raise OSError("jsonl_short_write")
                        handle.flush()
                        os.fsync(handle.fileno())
                    except OSError:
                        try:
                            handle.seek(start)
                            handle.truncate()
                            handle.flush()
                            os.fsync(handle.fileno())
                            rolled_back = True
                        except OSError:
                            self._unusable = True
                        raise
            except OSError:
                # Close can fail too; the disk outcome is then uncertain.
                if write_started and not rolled_back:
                    self._unusable = True
                raise
            self._events.append(event)
            self._by_id[event.event_id] = event
            return AppendResult(event.event_id,True)
