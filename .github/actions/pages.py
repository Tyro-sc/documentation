#!/usr/bin/env python3
import argparse
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath


ASSET = "documentation.tar.gz"
TEMPLATE = Path(__file__).parent / "template" / "index.html"


def version_name(version):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version) or version in {"current", ".", ".."}:
        raise ValueError(f"Invalid documentation version: {version!r}")
    return version


def check_docs(directory):
    if not (directory / "index.html").is_file():
        raise ValueError(f"Documentation has no index.html: {directory}")
    if any(path.is_symlink() for path in directory.rglob("*")):
        raise ValueError(f"Documentation contains a symlink: {directory}")


def archive_docs(source, archive):
    check_docs(source)
    with tarfile.open(archive, "w:gz") as tar:
        for path in sorted(source.rglob("*")):
            tar.add(path, arcname=path.relative_to(source), recursive=False)


def extract_docs(archive, destination):
    destination.mkdir()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsafe archive entry: {member.name}")
        tar.extractall(destination, filter="data")
    check_docs(destination)


def assemble_site(releases, latest, snapshot_version, snapshot, output):
    version_name(snapshot_version)
    if snapshot_version in releases:
        raise ValueError(f"Snapshot version collides with release: {snapshot_version}")
    if latest not in releases:
        raise ValueError(f"Latest release has no documentation: {latest}")
    check_docs(snapshot)
    output.mkdir()
    for version, archive in releases.items():
        version_name(version)
        extract_docs(archive, output / version)
    shutil.copytree(snapshot, output / snapshot_version)
    shutil.copytree(output / latest, output / "current")
    shutil.copyfile(TEMPLATE, output / "index.html")
    versions = sorted([*releases, snapshot_version], reverse=True)
    (output / "versions.json").write_text(json.dumps([{"version": version} for version in versions]) + "\n")


def gh(*args):
    return subprocess.run(["gh", *args], check=True, text=True, stdout=subprocess.PIPE).stdout


def releases():
    pages = json.loads(gh("api", "--paginate", "--slurp", "repos/{owner}/{repo}/releases?per_page=100"))
    return [release for page in pages for release in page
            if not release["draft"] and not release["prerelease"]]


def has_asset(release):
    return any(asset["name"] == ASSET for asset in release["assets"])


def publish_release(tag, source):
    version_name(tag)
    release = json.loads(gh("release", "view", tag, "--json", "assets"))
    if has_asset(release):
        print(f"{tag}: documentation asset already exists")
        return
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / ASSET
        archive_docs(source, archive)
        gh("release", "upload", tag, str(archive))
    print(f"{tag}: uploaded documentation")


def deploy(snapshot_version, snapshot, output):
    published = releases()
    latest = json.loads(gh("api", "repos/{owner}/{repo}/releases/latest"))["tag_name"]
    with tempfile.TemporaryDirectory() as temp:
        archives = {}
        for release in published:
            tag = version_name(release["tag_name"])
            if not has_asset(release):
                raise ValueError(f"Release {tag} is missing {ASSET}")
            directory = Path(temp) / tag
            directory.mkdir()
            gh("release", "download", tag, "--pattern", ASSET, "--dir", str(directory))
            archives[tag] = directory / ASSET
        assemble_site(archives, latest, snapshot_version, snapshot, output)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    release = commands.add_parser("release")
    release.add_argument("tag")
    release.add_argument("source", type=Path)
    site = commands.add_parser("assemble")
    site.add_argument("snapshot_version")
    site.add_argument("snapshot", type=Path)
    site.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "release":
        publish_release(args.tag, args.source)
    else:
        deploy(args.snapshot_version, args.snapshot, args.output)


if __name__ == "__main__":
    main()
