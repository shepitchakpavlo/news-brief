"""news_selfcase.py — citation/path/archive regression checks for the compact self-check."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import finish
import finish_mark as fm


def check_citation():
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "home"
        (home / "cache").mkdir(parents=True)
        arts = [{"id": 1, "url": "https://a/1"}, {"id": 12, "url": "https://a/12"},
                {"id": 123, "url": "https://a/123"}, {"id": 2, "url": "https://a/2/"}]
        (home / "cache" / "input_2026-12-21.json").write_text(
            json.dumps({"articles": arts}), encoding="utf-8")
        src = {"adapter": "blogwatcher"}

        def ids(text):
            return fm.cited_ids(home, "2026-12-21", text, src, True)[0]

        assert ids("- item https://a/123") == [123], "prefix/embedded collision"
        assert ids("- item https://a/12") == [12]
        assert ids("- item https://a/1") == [1]
        assert ids("- [x](https://a/12)") == [12], "markdown link destination"
        assert ids("- item https://a/2") == [2], "trailing slash normalized"
        assert ids("- item https://a/1?utm=1") is None, "query must not match plain url"
        assert ids("- item https://a/1#sec") is None, "fragment must not match plain url"
        assert ids("- item https://evil/?u=https://a/1") is None, "embedded url in query"
        assert ids("- item prefixhttps://a/1") is None, "URL must be a whole token"
        assert ids("- item `https://a/1`") is None, "code span is not a citation"
        assert ids("```\n- item https://a/1\n```") is None, "fenced code is not a citation"
        assert ids("- item https://a/12/") == [12]
        assert ids("- item https://other/x") is None
        # symlink and outside paths are refused by finish._file_text
        good = Path(td) / "digest.md"
        good.write_text("- item https://a/1\n", encoding="utf-8")
        assert finish._file_text(str(good), home) == "- item https://a/1\n"
        link = Path(td) / "link.md"
        os.symlink(good, link)
        for bad in (link, Path("/etc/hosts"), home / "missing.md", Path(td)):
            try:
                finish._file_text(str(bad), home)
            except (OSError, UnicodeDecodeError):
                pass
            else:
                raise AssertionError(f"unsafe --file accepted: {bad}")
        # archive symlink dir refused; exclusive archive names never overwrite
        arch = Path(td) / "arch"
        arch.mkdir()
        p1 = finish._write_archive(arch, "2026-12-21", "one")
        p2 = finish._write_archive(arch, "2026-12-21", "two")
        assert p1 != p2 and p1.read_text(encoding="utf-8") == "one"
        assert p2.read_text(encoding="utf-8") == "two"
        bad_arch = Path(td) / "archlink"
        os.symlink(arch, bad_arch)
        try:
            finish._write_archive(bad_arch, "2026-12-21", "x")
        except OSError:
            pass
        else:
            raise AssertionError("symlink archive dir accepted")
    return 13
