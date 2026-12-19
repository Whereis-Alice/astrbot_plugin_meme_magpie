"""A copied data directory must not lose its library during startup cleanup."""

import asyncio
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from astrbot_plugin_meme_magpie.core.db.database_service import DatabaseService
from astrbot_plugin_meme_magpie.core.maintenance.service import MaintenanceService


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def test_cross_platform_restore_preserves_relations_and_pending_ids(tmp_path):
    root = tmp_path / "astrbot_plugin_meme_magpie"
    db = DatabaseService(root / "cache/emoji.db")
    image = root / "categories/happy/hello.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"hello")
    pending = root / "pending/next.png"
    pending.parent.mkdir()
    pending.write_bytes(b"next")
    old = "/old/astrbot_plugin_meme_magpie/categories/happy/hello.png"
    old_pending = r"D:\old\astrbot_plugin_meme_magpie\pending\next.png"
    asyncio.run(db.save_index({old: {
        "hash": _hash(b"hello"), "category": "happy", "tags": ["hi"],
        "scenes": ["arrival"], "is_favorite": 1, "use_count": 7,
    }}))
    pid = asyncio.run(db.insert_pending({
        "path": old_pending, "hash": _hash(b"next"), "category": "happy",
        "tags": ["next"], "scenes": ["queue"],
    }))
    db.upsert_embedding(old, b"vector", 1, "test")
    db.set_embedding_hash(old, "fingerprint")
    with db._get_connection() as conn:
        conn.execute("INSERT INTO meme_source(source_id,source_type,name) VALUES ('source','test','Test')")
        conn.execute("INSERT INTO meme_source_item(source_id,external_id,path) VALUES ('source','id',?)", (old,))
        conn.execute(
            "INSERT INTO meme_source_item(source_id,external_id,metadata_json) VALUES ('source','queued',?)",
            (json.dumps({"pending_path": old_pending}),),
        )
    assert asyncio.run(db.repair_storage_paths(root)) == (2, 0)
    assert asyncio.run(db.repair_storage_paths(root)) == (0, 0)
    row = db.get_emoji(str(image))
    assert row["is_favorite"] and row["use_count"] == 7
    assert row["tags"] == ["hi"] and row["scenes"] == ["arrival"]
    assert db.get_pending(pid)["path"] == str(pending)
    assert db.get_pending(pid)["tags"] == ["next"]
    assert db.get_pending(pid)["scenes"] == ["queue"]
    assert db.get_all_embedding_paths() == [str(image)]
    assert db.get_all_embedding_hashes() == {str(image): "fingerprint"}
    assert db.get_source_item("source", "id")["path"] == str(image)
    assert asyncio.run(db.promote_source_pending_path(str(pending), str(image))) == 1
    assert db.get_source_item("source", "queued")["path"] == str(image)
    with db._get_connection() as conn:
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()


@pytest.mark.parametrize("wrong", [None, b"different"])
def test_partial_restore_defers_startup_cleanup_and_retries(tmp_path, wrong):
    root = tmp_path / "astrbot_plugin_meme_magpie"
    db = DatabaseService(root / "cache/emoji.db")
    rel = "categories/happy/a.png"
    dest = root / rel
    dest.parent.mkdir(parents=True)
    if wrong:
        dest.write_bytes(wrong)
    asyncio.run(db.save_index({rel: {"hash": _hash(b"correct"), "category": "happy"}}))
    maintenance = MaintenanceService(SimpleNamespace(base_dir=root, db_service=db))
    maintenance._cleanup_orphans = AsyncMock()
    maintenance._clean_legacy_files = AsyncMock()
    asyncio.run(maintenance.run_startup_cleanup())
    assert db.get_all_paths() == [rel]
    maintenance._cleanup_orphans.assert_not_awaited()
    maintenance._clean_legacy_files.assert_not_awaited()
    dest.write_bytes(b"correct")
    asyncio.run(maintenance.run_startup_cleanup())
    assert db.get_all_paths() == [str(dest)]
    maintenance._cleanup_orphans.assert_awaited_once()


def test_same_location_partial_copy_and_conflicting_rows_are_preserved(tmp_path):
    root = tmp_path / "astrbot_plugin_meme_magpie"
    db = DatabaseService(root / "cache/emoji.db")
    rel = "categories/happy/a.png"
    dest = root / rel
    dest.parent.mkdir(parents=True)
    asyncio.run(db.save_index({
        str(dest): {"category": "happy", "hash": _hash(b"other")},
        rel: {"category": "happy", "hash": _hash(b"correct")},
    }))
    assert asyncio.run(db.repair_storage_paths(root)) == (0, 2)
    dest.write_bytes(b"correct")
    assert asyncio.run(db.repair_storage_paths(root)) == (0, 1)
    assert set(db.get_all_paths()) == {str(dest), rel}
