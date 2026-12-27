import importlib.util
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("pages", Path(__file__).with_name("pages.py"))
pages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pages)


class PagesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def directory(self, name, text):
        directory = self.root / name
        directory.mkdir()
        (directory / "index.html").write_text(text)
        return directory

    def test_assembles_releases_snapshot_and_latest_current(self):
        releases = {}
        for version in ("1.0.0", "1.4.0"):
            source = self.directory("source-" + version, version)
            archive = self.root / (version + ".tar.gz")
            pages.archive_docs(source, archive)
            releases[version] = archive
        snapshot = self.directory("snapshot", "snapshot")
        output = self.root / "site"
        pages.assemble_site(releases, "1.4.0", "1.5.0-SNAPSHOT", snapshot, output)
        self.assertEqual((output / "current/index.html").read_text(), "1.4.0")
        self.assertEqual((output / "1.0.0/index.html").read_text(), "1.0.0")
        self.assertEqual((output / "1.5.0-SNAPSHOT/index.html").read_text(), "snapshot")
        self.assertEqual({entry["version"] for entry in json.loads((output / "versions.json").read_text())},
                         {"1.0.0", "1.4.0", "1.5.0-SNAPSHOT"})
        self.assertFalse(any(path.is_symlink() for path in output.rglob("*")))

    def test_fails_if_release_archive_is_missing(self):
        snapshot = self.directory("snapshot", "snapshot")
        with self.assertRaises((FileNotFoundError, ValueError)):
            pages.assemble_site({"1.0.0": self.root / "missing.tar.gz"}, "1.0.0",
                                "1.5.0-SNAPSHOT", snapshot, self.root / "site")

    def test_rejects_archive_path_traversal(self):
        archive = self.root / "bad.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            member = tarfile.TarInfo("../outside")
            tar.addfile(member)
        snapshot = self.directory("snapshot", "snapshot")
        with self.assertRaises(ValueError):
            pages.assemble_site({"1.0.0": archive}, "1.0.0",
                                "1.5.0-SNAPSHOT", snapshot, self.root / "site")
        self.assertFalse((self.root / "outside").exists())

    def test_rejects_snapshot_collision_with_release(self):
        snapshot = self.directory("snapshot", "snapshot")
        with self.assertRaises(ValueError):
            pages.assemble_site({"1.0.0": self.root / "missing.tar.gz"}, "1.0.0",
                                "1.0.0", snapshot, self.root / "site")

    def test_release_uploads_generated_docs_only_when_asset_is_missing(self):
        source = self.directory("release", "released")
        uploads = []

        def fake_gh(*args):
            if args[:2] == ("release", "view"):
                return json.dumps({"assets": [] if not uploads else [{"name": pages.ASSET}]})
            self.assertEqual(args[:3], ("release", "upload", "1.5.0"))
            with tarfile.open(args[3], "r:gz") as archive:
                uploads.append(archive.extractfile("index.html").read().decode())
            return ""

        with patch.object(pages, "gh", side_effect=fake_gh):
            pages.publish_release("1.5.0", source)
            pages.publish_release("1.5.0", source)
        self.assertEqual(uploads, ["released"])

    def test_deploy_fails_instead_of_skipping_a_release_without_asset(self):
        with patch.object(pages, "releases", return_value=[{"tag_name": "1.0.0", "assets": []}]), \
                patch.object(pages, "gh", return_value='{"tag_name":"1.0.0"}'):
            with self.assertRaisesRegex(ValueError, "missing documentation.tar.gz"):
                pages.deploy("1.5.0-SNAPSHOT", self.root, self.root / "site")


if __name__ == "__main__":
    unittest.main()
