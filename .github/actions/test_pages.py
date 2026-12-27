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

    def test_assembles_releases_and_latest_current_without_snapshot(self):
        releases = {}
        for version in ("1.0.0", "1.4.0"):
            source = self.directory("source-" + version, version)
            archive = self.root / (version + ".tar.gz")
            pages.archive_docs(source, archive)
            releases[version] = archive
        output = self.root / "target" / "site"
        pages.assemble_site(releases, "1.4.0", output)
        self.assertEqual((output / "current/index.html").read_text(), "1.4.0")
        self.assertEqual((output / "1.0.0/index.html").read_text(), "1.0.0")
        self.assertEqual({entry["version"] for entry in json.loads((output / "versions.json").read_text())},
                         {"1.0.0", "1.4.0"})
        self.assertFalse(any(path.is_symlink() for path in output.rglob("*")))

    def test_fails_if_release_archive_is_missing(self):
        with self.assertRaises((FileNotFoundError, ValueError)):
            pages.assemble_site({"1.0.0": self.root / "missing.tar.gz"}, "1.0.0", self.root / "site")

    def test_rejects_archive_path_traversal(self):
        archive = self.root / "bad.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            member = tarfile.TarInfo("../outside")
            tar.addfile(member)
        with self.assertRaises(ValueError):
            pages.assemble_site({"1.0.0": archive}, "1.0.0", self.root / "site")
        self.assertFalse((self.root / "outside").exists())

    def test_release_uploads_generated_docs_only_when_asset_is_missing(self):
        source = self.directory("release", "released")
        uploads = []

        def fake_gh(*args):
            self.assertEqual(args[:3], ("release", "upload", "1.5.0"))
            with tarfile.open(args[3], "r:gz") as archive:
                uploads.append(archive.extractfile("index.html").read().decode())
            return ""

        release = {"tag_name": "1.5.0", "draft": False, "prerelease": False, "assets": []}
        with patch.object(pages, "all_releases", return_value=[release]), patch.object(pages, "gh", side_effect=fake_gh):
            pages.publish_release("1.5.0", source)
            release["assets"] = [{"name": pages.ASSET}]
            pages.publish_release("1.5.0", source)
        self.assertEqual(uploads, ["released"])

    def test_creates_missing_release_before_upload(self):
        source = self.directory("release", "released")
        with patch.object(pages, "all_releases", return_value=[]), patch.object(pages, "gh", return_value="") as gh:
            pages.publish_release("1.5.0", source)
        self.assertEqual(gh.call_args_list[0].args, ("release", "create", "1.5.0", "--verify-tag", "--title", "1.5.0", "--notes", ""))
        self.assertEqual(gh.call_args_list[1].args[:3], ("release", "upload", "1.5.0"))

    def test_does_not_publish_drafts_or_prereleases(self):
        source = self.directory("release", "released")
        for field in ("draft", "prerelease"):
            release = {"tag_name": "1.5.0", "draft": False, "prerelease": False, "assets": []}
            release[field] = True
            with self.subTest(field=field), patch.object(pages, "all_releases", return_value=[release]), \
                    patch.object(pages, "gh") as gh:
                with self.assertRaises(ValueError):
                    pages.publish_release("1.5.0", source)
                gh.assert_not_called()

    def test_rejects_snapshot_tag_without_creating_release(self):
        with patch.object(pages, "gh") as gh:
            with self.assertRaises(ValueError):
                pages.publish_release("1.5.0-SNAPSHOT", self.root)
            gh.assert_not_called()

    def test_release_list_excludes_snapshot_tags(self):
        release = {"draft": False, "prerelease": False}
        with patch.object(pages, "all_releases", return_value=[
            {**release, "tag_name": "1.4.0"},
            {**release, "tag_name": "1.5.0-SNAPSHOT"},
        ]):
            self.assertEqual([item["tag_name"] for item in pages.releases()], ["1.4.0"])

    def test_deploy_fails_instead_of_skipping_a_release_without_asset(self):
        with patch.object(pages, "releases", return_value=[{"tag_name": "1.0.0", "assets": []}]), \
                patch.object(pages, "gh", return_value='{"tag_name":"1.0.0"}'):
            with self.assertRaisesRegex(ValueError, "missing documentation.tar.gz"):
                pages.deploy(self.root / "site")


if __name__ == "__main__":
    unittest.main()
