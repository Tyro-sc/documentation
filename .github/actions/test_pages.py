import importlib.util
import json
import shutil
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

    def test_deploy_uses_latest_eligible_release_when_api_latest_is_snapshot(self):
        release = {"draft": False, "prerelease": False, "assets": [{"name": pages.ASSET}]}
        published = [
            {**release, "tag_name": "1.0.0", "created_at": "2024-01-01T00:00:00Z"},
            {**release, "tag_name": "1.4.0", "created_at": "2024-02-01T00:00:00Z"},
            {**release, "tag_name": "1.5.0-SNAPSHOT", "created_at": "2024-03-01T00:00:00Z"},
        ]
        archives = {}
        for item in published[:2]:
            tag = item["tag_name"]
            archives[tag] = self.root / (tag + ".tar.gz")
            pages.archive_docs(self.directory("source-" + tag, tag), archives[tag])

        def fake_gh(*args):
            if args[0] == "api":
                return '{"tag_name":"1.5.0-SNAPSHOT"}'
            self.assertEqual(args[:2], ("release", "download"))
            shutil.copyfile(archives[args[2]], Path(args[-1]) / pages.ASSET)
            return ""

        output = self.root / "site"
        with patch.object(pages, "all_releases", return_value=published), patch.object(pages, "gh", side_effect=fake_gh):
            pages.deploy(output)
        self.assertEqual((output / "current/index.html").read_text(), "1.4.0")
        self.assertFalse((output / "1.5.0-SNAPSHOT").exists())

    def test_deploy_preserves_eligible_api_latest(self):
        release = {"assets": [{"name": pages.ASSET}]}
        published = [
            {**release, "tag_name": "1.0.0", "created_at": "2024-01-01T00:00:00Z"},
            {**release, "tag_name": "1.4.0", "created_at": "2024-02-01T00:00:00Z"},
        ]
        with patch.object(pages, "releases", return_value=published), \
                patch.object(pages, "gh", return_value='{"tag_name":"1.0.0"}'), \
                patch.object(pages, "assemble_site") as assemble:
            pages.deploy(self.root / "site")
        self.assertEqual(assemble.call_args.args[1], "1.0.0")

    def test_deploy_fails_when_no_releases_are_eligible(self):
        with patch.object(pages, "releases", return_value=[]), patch.object(pages, "gh") as gh:
            with self.assertRaisesRegex(ValueError, "No eligible releases"):
                pages.deploy(self.root / "site")
            gh.assert_not_called()

    def test_deploy_filters_releases_since_version_and_normalizes_v_prefix(self):
        published = [
            {"tag_name": "1.0.0", "draft": False, "prerelease": False, "created_at": "2022-01-01T00:00:00Z", "assets": []},
            {"tag_name": "1.3.0", "draft": False, "prerelease": False, "created_at": "2023-01-01T00:00:00Z", "assets": []},
            {"tag_name": "1.4.0", "draft": False, "prerelease": False, "created_at": "2024-01-01T00:00:00Z", "assets": [{"name": pages.ASSET}]},
            {"tag_name": "v1.5.0", "draft": False, "prerelease": False, "created_at": "2025-01-01T00:00:00Z", "assets": [{"name": pages.ASSET}]},
            {"tag_name": "v1.10.0", "draft": False, "prerelease": False, "created_at": "2026-01-01T00:00:00Z", "assets": [{"name": pages.ASSET}]},
        ]
        archives = {}
        for item in published[2:]:
            tag = item["tag_name"]
            archives[tag] = self.root / (tag + ".tar.gz")
            pages.archive_docs(self.directory("source-" + tag, tag), archives[tag])

        downloaded = []

        def fake_gh(*args):
            if args[0] == "api":
                return '{"tag_name":"v1.10.0"}'
            self.assertEqual(args[:2], ("release", "download"))
            downloaded.append(args[2])
            shutil.copyfile(archives[args[2]], Path(args[-1]) / pages.ASSET)
            return ""

        for since_arg in ("1.4.0", "v1.4.0"):
            downloaded.clear()
            output = self.root / f"site-{since_arg}"
            with self.subTest(since=since_arg), \
                    patch.object(pages, "all_releases", return_value=published), \
                    patch.object(pages, "gh", side_effect=fake_gh):
                pages.deploy(output, since=since_arg)
            self.assertEqual(downloaded, ["1.4.0", "v1.5.0", "v1.10.0"])
            self.assertEqual((output / "current/index.html").read_text(), "v1.10.0")
            self.assertEqual((output / "1.4.0/index.html").read_text(), "1.4.0")
            self.assertEqual((output / "1.5.0/index.html").read_text(), "v1.5.0")
            self.assertEqual((output / "1.10.0/index.html").read_text(), "v1.10.0")
            self.assertFalse((output / "1.0.0").exists())
            self.assertFalse((output / "1.3.0").exists())
            self.assertFalse((output / "v1.5.0").exists())
            self.assertEqual(
                [entry["version"] for entry in json.loads((output / "versions.json").read_text())],
                ["1.10.0", "1.5.0", "1.4.0"],
            )

    def test_deploy_fails_when_no_releases_match_since(self):
        published = [
            {"tag_name": "1.4.0", "draft": False, "prerelease": False, "assets": [{"name": pages.ASSET}]},
        ]
        with patch.object(pages, "all_releases", return_value=published), patch.object(pages, "gh") as gh:
            with self.assertRaisesRegex(ValueError, "No eligible releases found since 2.0.0"):
                pages.deploy(self.root / "site", since="2.0.0")
            gh.assert_not_called()

    def test_deploy_fails_on_invalid_since_version(self):
        published = [
            {"tag_name": "1.4.0", "draft": False, "prerelease": False, "assets": [{"name": pages.ASSET}]},
        ]
        with patch.object(pages, "all_releases", return_value=published), patch.object(pages, "gh") as gh:
            with self.assertRaisesRegex(ValueError, "Unsupported version format"):
                pages.deploy(self.root / "site", since="not-a-version")
            gh.assert_not_called()

    def test_deploy_rejects_duplicate_normalized_versions(self):
        published = [
            {"tag_name": "1.5.0", "created_at": "2025-01-01T00:00:00Z", "assets": [{"name": pages.ASSET}]},
            {"tag_name": "v1.5.0", "created_at": "2025-01-02T00:00:00Z", "assets": [{"name": pages.ASSET}]},
        ]
        with patch.object(pages, "releases", return_value=published), \
                patch.object(pages, "gh", return_value='{"tag_name":"v1.5.0"}'):
            with self.assertRaisesRegex(ValueError, "Duplicate documentation version: 1.5.0"):
                pages.deploy(self.root / "site")

    def test_cli_assemble_passes_since_argument(self):
        with patch("sys.argv", ["pages.py", "assemble", str(self.root / "site"), "--since", "v1.4.0"]), \
                patch.object(pages, "deploy") as deploy:
            pages.main()
        deploy.assert_called_once_with(self.root / "site", since="v1.4.0")


if __name__ == "__main__":
    unittest.main()
