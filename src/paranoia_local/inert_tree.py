"""Materialize a pinned Git tree without checkout, filters, or executable links."""

from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterator

from . import inert_git, git_objects


@dataclass(frozen=True)
class MaterializedTree:
    root: Path
    repository: Path
    manifest: Path
    history: Path


@dataclass(frozen=True)
class EvidenceWorkspace:
    launch: Path
    tree: MaterializedTree

    def cwd_for(self, engine_name: str) -> Path:
        # Claude's Read/Grep/Glob tools do not traverse a directory symlink from
        # the disposable launch root. Its explicit read-only tool allowlist can
        # safely start at the inert root itself. Codex has shell reads, so it keeps
        # the launch-root symlink: /tmp exclusions then place evidence outside its
        # writable sandbox root while leaving the same bytes readable.
        return self.tree.root if engine_name == "claude" else self.launch


def _safe_path(raw: bytes) -> Path:
    text = raw.decode("utf-8", errors="surrogateescape")
    pure = PurePosixPath(text)
    if not text or pure.is_absolute() or ".." in pure.parts or "." in pure.parts:
        raise RuntimeError(f"unsafe Git tree path: {text!r}")
    return Path(*pure.parts)


@dataclass(frozen=True)
class TreeEntry:
    mode: str
    kind: str
    oid: str
    raw_path: bytes
    size: int | None


def _entries(repo: Path, snapshot: str) -> list[TreeEntry]:
    output = inert_git.run(repo, ["ls-tree", "-rlz", "--full-tree", snapshot])
    entries: list[TreeEntry] = []
    for record in output.split(b"\0"):
        if not record:
            continue
        meta, sep, path = record.partition(b"\t")
        fields = meta.decode("ascii").split()
        if not sep or len(fields) != 4:
            raise RuntimeError("malformed git ls-tree record")
        mode, kind, oid, raw_size = fields
        git_objects.validate_oid(oid)
        _safe_path(path)
        if kind == "blob":
            if not raw_size.isascii() or not raw_size.isdecimal():
                raise RuntimeError(f"invalid blob size for {oid}")
            size = int(raw_size)
        elif raw_size == "-":
            size = None
        else:
            raise RuntimeError(f"invalid non-blob size for {oid}")
        entries.append(TreeEntry(mode, kind, oid, path, size))
    return entries


def _shared_directory(parent: Path) -> Path | None:
    """Share only between concurrent workspaces belonging to this operator."""
    if not hasattr(os, "getuid"):
        return None
    directory = parent / f"paranoia-blobs-{os.getuid()}"
    try:
        directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
        if (stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
                and stat.S_IMODE(info.st_mode) == 0o700):
            return directory
    except OSError:
        pass
    return None


def _reuse_blob(shared: Path, target: Path, data: bytes) -> bool:
    try:
        os.link(shared, target, follow_symlinks=False)
    except OSError:
        return False
    info = target.lstat()
    if (stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o444
            and info.st_size == len(data) and target.read_bytes() == data):
        return True
    target.unlink()
    return False


def _write_blob(target: Path, data: bytes, shared: Path | None) -> None:
    # Only link files created here, never the working tree or Git object store.
    if shared is not None and _reuse_blob(shared, target, data):
        return

    with target.open("xb") as stream:
        stream.write(data)
    target.chmod(0o444)
    if shared is not None:
        try:
            # Publish a fully written file atomically. If another writer won,
            # use its copy so simultaneous starts share the large files too.
            os.link(target, shared)
        except FileExistsError:
            target.unlink()
            if not _reuse_blob(shared, target, data):
                _write_blob(target, data, None)
        except OSError:
            pass  # Plain read-only copy on filesystems without hardlinks.


def materialize(repo: Path, snapshot: str, root: Path, *,
                shared: Path | None = None, used: set[Path] | None = None) -> MaterializedTree:
    inert_git.require_supported_version()
    root.mkdir(parents=True, exist_ok=False)
    repository = root / "repository"
    repository.mkdir()
    manifest_rows: list[dict[str, str | int]] = []
    entries = _entries(repo, snapshot)
    blobs = git_objects.read_blobs(
        repo, (git_objects.BlobRequest(entry.oid, entry.size)
               for entry in entries if entry.kind == "blob" and entry.size is not None),
    )
    for entry in entries:
        mode, kind, oid, raw_path = entry.mode, entry.kind, entry.oid, entry.raw_path
        relative = _safe_path(raw_path)
        target = repository / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if kind == "blob":
            data = next(blobs)
            if mode == "120000":
                rendered = b"PARANOIA INERT SYMLINK TARGET\n" + data
                record_kind = "symlink"
            else:
                rendered = data
                record_kind = "executable" if mode == "100755" else "file"
            link = None
            if shared is not None and used is not None and mode != "120000":
                link = shared / oid
                used.add(link)
            _write_blob(target, rendered, link)
            manifest_rows.append({
                "path": raw_path.decode("utf-8", errors="backslashreplace"),
                "kind": record_kind,
                "mode": mode,
                "oid": oid,
                "bytes": len(data),
            })
        elif kind == "commit" and mode == "160000":
            target.write_text(f"PARANOIA INERT GITLINK OID\n{oid}\n", encoding="ascii")
            target.chmod(0o444)
            manifest_rows.append({
                "path": raw_path.decode("utf-8", errors="backslashreplace"),
                "kind": "gitlink",
                "mode": mode,
                "oid": oid,
                "bytes": 0,
            })
        else:
            raise RuntimeError(f"unsupported tree entry {mode} {kind} at {relative}")

    manifest = root / "MANIFEST.json"
    manifest.write_text(
        json.dumps({"snapshot": snapshot, "entries": manifest_rows}, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    history = root / "HISTORY.txt"
    history.write_text(
        inert_git.text(
            repo,
            [
                "log", "--no-patch", "--max-count=100",
                "--format=%H%x09%aI%x09%an%x09%s", snapshot,
            ],
        ),
        encoding="utf-8",
        errors="surrogateescape",
    )
    manifest.chmod(0o444)
    history.chmod(0o444)
    return MaterializedTree(root=root, repository=repository, manifest=manifest, history=history)


@contextmanager
def materialized(repo: Path, snapshot: str) -> Iterator[MaterializedTree]:
    parent = Path(tempfile.mkdtemp(prefix="paranoia-evidence-"))
    root = parent / "evidence"
    used: set[Path] = set()
    try:
        yield materialize(repo, snapshot, root, shared=_shared_directory(parent.parent), used=used)
    finally:
        shutil.rmtree(parent, ignore_errors=True)
        for link in used:
            try:
                if link.lstat().st_nlink == 1:
                    link.unlink()
            except OSError:
                pass


@contextmanager
def evidence_workspace(repo: Path, snapshot: str) -> Iterator[EvidenceWorkspace]:
    with materialized(repo, snapshot) as tree:
        launch = tree.root.parent / "launch"
        launch.mkdir()
        (launch / "repository").symlink_to(tree.repository, target_is_directory=True)
        (launch / "EVIDENCE_MANIFEST.json").symlink_to(tree.manifest)
        (launch / "HISTORY.txt").symlink_to(tree.history)
        yield EvidenceWorkspace(launch=launch, tree=tree)
