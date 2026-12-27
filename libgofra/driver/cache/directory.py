from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from libgofra.driver.cache.vcs import try_create_cache_gitignore
from libgofra.targets import get_all_target_triplets
from libgofra.targets.target import Target

EXCLUDED_CLEANUP_FILENAMES = frozenset({".gitignore"})


@dataclass(slots=True)
class CleanupResult:
    removed: list[Path] = field(default_factory=list)
    removed_files: int = 0
    freed_bytes: int = 0

    def add_file(self, path: Path, size: int) -> None:
        self.removed.append(path)
        self.removed_files += 1
        self.freed_bytes += size

    def add_dir(self, path: Path) -> None:
        self.removed.append(path)


def get_cache_file_extensions(*, all: bool) -> frozenset[str]:
    targets = [
        target
        for triplet in get_all_target_triplets()
        for target in (Target.from_triplet(triplet),)
    ]

    intermediates = {
        suffix
        for target in targets
        for suffix in (
            target.file_assembly_suffix,
            target.file_object_suffix,
        )
        if suffix
    }

    artifacts = {
        suffix
        for target in targets
        for suffix in (
            target.file_library_dynamic_suffix,
            target.file_library_static_suffix,
        )
        if suffix
    }

    return frozenset(intermediates | artifacts) if all else frozenset(intermediates)


def prepare_build_cache_directory(path: Path) -> None:
    """Try to create and fill cache directory with required files."""
    if path.exists():
        return

    path.mkdir(exist_ok=False, parents=True)
    try_create_cache_gitignore(path)


def cleanup_build_cache_directory(
    path: Path,
    *,
    dry_run: bool = False,
    all: bool = False,
) -> CleanupResult:
    """Remove cache files related to Gofra from the cache directory."""
    extensions = get_cache_file_extensions(all=all)
    result = CleanupResult()
    _cleanup_into(path, path, extensions, dry_run=dry_run, result=result)
    return result


def _cleanup_into(
    root: Path,
    current: Path,
    extensions: frozenset[str],
    *,
    dry_run: bool,
    result: CleanupResult,
) -> bool:
    has_content = False
    gitignore_entries: list[Path] = []

    for entry in current.iterdir():
        if entry.is_dir() and not entry.is_symlink():
            child_empty = _cleanup_into(
                root,
                entry,
                extensions,
                dry_run=dry_run,
                result=result,
            )
            if child_empty and entry != root:
                if not dry_run:
                    entry.rmdir()
                result.add_dir(entry)
            else:
                has_content = True
            continue

        if entry.name in EXCLUDED_CLEANUP_FILENAMES:
            # Not content on its own: a directory with only .gitignore is
            # considered empty and removed together with it.
            gitignore_entries.append(entry)
            continue

        if not _is_removable(root, entry, extensions=extensions):
            has_content = True
            continue

        size = _safe_size(entry)
        if not dry_run:
            entry.unlink(missing_ok=True)
        result.add_file(entry, size)

    if not has_content:
        for gi in gitignore_entries:
            size = _safe_size(gi)
            if not dry_run:
                gi.unlink(missing_ok=True)
            result.add_file(gi, size)

    return not has_content


def _safe_size(path: Path) -> int:
    try:
        return path.lstat().st_size
    except OSError:
        return 0


def _is_removable(
    cache_path: Path,
    path: Path,
    *,
    extensions: Iterable[str],
) -> bool:
    """Check whether ``path`` is a Gofra cache artifact safe to remove."""
    return path.absolute().is_relative_to(cache_path.absolute()) and (
        path.suffix == ""  # executables without extension
        or path.suffix in extensions
    )
