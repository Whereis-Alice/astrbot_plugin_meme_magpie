"""Recover managed images after moving an AstrBot data directory."""

import hashlib
import json
import sqlite3
from pathlib import Path, PurePosixPath

_CHILDREN = {
    "emoji": ("emoji_tag", "emoji_scene", "emoji_embedding", "emoji_embedding_state", "meme_source_item"),
    "emoji_pending": ("emoji_pending_tag", "emoji_pending_scene"),
}


def managed_suffix(path: str, root_name: str) -> Path | None:
    """Keep the exact subdirectory, never guess by a basename alone."""
    parts = PurePosixPath(path.replace("\\", "/")).parts
    if ".." in parts:
        return None
    for i, part in enumerate(parts[:-1]):
        if part in {"categories", "pending"} and (
            i == 0 or parts[i - 1].casefold() == root_name.casefold()
        ):
            return Path(*parts[i:])
    return None


def repair_moved_images(conn: sqlite3.Connection, root: Path) -> tuple[int, int]:
    """Rebind matching files and their references in one transaction.

    This keeps Magpie's absolute runtime keys and SQLite schema. Missing or
    ambiguous rows are left intact so an interrupted restore can be resumed.
    """
    root = root.resolve()
    changes = []
    unresolved = 0
    for parent in _CHILDREN:
        rows = conn.execute(f"SELECT path, hash FROM {parent}").fetchall()
        occupied = {Path(row[0]) for row in rows}
        for old, digest in rows:
            path = Path(old)
            if path.is_relative_to(root) and ".." not in path.parts:
                # Also protect partial restores made at the original location.
                # Do not rehash the entire library on every normal startup.
                if not path.is_file():
                    unresolved += 1
                continue
            suffix = managed_suffix(old, root.name)
            expected_dir = "pending" if parent == "emoji_pending" else "categories"
            if not suffix or suffix.parts[0] != expected_dir:
                unresolved += 1
                continue
            dest = root / suffix
            try:
                if dest in occupied or not dest.is_file() or dest.resolve() != dest:
                    unresolved += 1
                    continue
                with dest.open("rb") as f:
                    matches = hashlib.file_digest(f, "sha256").hexdigest() == digest
            except (OSError, ValueError, RuntimeError):
                matches = False
            if not matches:
                unresolved += 1
                continue
            changes.append((parent, old, str(dest), digest))
            occupied.add(dest)

    if changes:
        pending_moves = {old: dest for parent, old, dest, _ in changes if parent == "emoji_pending"}
        conn.execute("BEGIN IMMEDIATE")
        try:
            # Existing databases have ON DELETE CASCADE but no ON UPDATE.
            conn.execute("PRAGMA defer_foreign_keys=ON")
            for parent, old, dest, digest in changes:
                updated = conn.execute(
                    f"UPDATE {parent} SET path=? WHERE path=? AND hash=?", (dest, old, digest)
                )
                if updated.rowcount != 1:
                    raise sqlite3.IntegrityError("image changed during restore")
                for table in _CHILDREN[parent]:
                    conn.execute(f"UPDATE {table} SET path=? WHERE path=?", (dest, old))
            if pending_moves:
                rows = conn.execute(
                    "SELECT source_id, external_id, metadata_json FROM meme_source_item "
                    "WHERE path IS NULL AND metadata_json IS NOT NULL"
                ).fetchall()
                for source, external, payload in rows:
                    try:
                        metadata = json.loads(payload)
                    except (TypeError, ValueError):
                        continue
                    old = metadata.get("pending_path") if isinstance(metadata, dict) else None
                    if isinstance(old, str) and old in pending_moves:
                        metadata["pending_path"] = pending_moves[old]
                        conn.execute(
                            "UPDATE meme_source_item SET metadata_json=? "
                            "WHERE source_id=? AND external_id=?",
                            (json.dumps(metadata, ensure_ascii=False), source, external),
                        )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return len(changes), unresolved
