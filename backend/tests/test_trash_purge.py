"""The workspace trash is emptied of old items, and only of old items."""

import os
import time

from backend.executors import fileops

DAY = 86400


def _slot(workspace, name, age_days):
    slot = workspace / fileops.TRASH_DIR / name
    slot.mkdir(parents=True)
    (slot / "old.txt").write_text("x")
    stamp = time.time() - age_days * DAY
    os.utime(slot, (stamp, stamp))
    return slot


def test_purge_removes_only_expired_slots(workspace):
    old = _slot(workspace, "aaaa1111", fileops.TRASH_MAX_AGE_DAYS + 1)
    fresh = _slot(workspace, "bbbb2222", 1)

    assert fileops.purge_trash() == 1
    assert not old.exists()
    assert fresh.exists()


def test_purge_with_no_trash_is_a_noop(workspace):
    assert fileops.purge_trash() == 0


def test_purge_never_touches_files_outside_the_trash(workspace):
    keep = workspace / "notes.txt"
    keep.write_text("keep me")
    old = time.time() - 365 * DAY
    os.utime(keep, (old, old))
    _slot(workspace, "cccc3333", 365)

    fileops.purge_trash()

    assert keep.read_text() == "keep me"


def test_purge_unlinks_a_symlink_without_following_it(workspace, tmp_path):
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "precious.txt").write_text("safe")
    trash = workspace / fileops.TRASH_DIR
    trash.mkdir()
    link = trash / "dddd4444"
    link.symlink_to(target, target_is_directory=True)
    old = time.time() - 365 * DAY
    os.utime(link, (old, old), follow_symlinks=False)

    assert fileops.purge_trash() == 1
    assert not link.is_symlink()
    assert (target / "precious.txt").read_text() == "safe"
