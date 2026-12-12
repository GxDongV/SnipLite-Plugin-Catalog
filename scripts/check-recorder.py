"""Compare the recorder release with the catalog and the client-facing Pages copy."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "sniplite.screen-recorder"
REPO = "GxDongV/SnipLite-ScreenRecorder"
PAGES = "https://gxdongv.github.io/SnipLite-Plugin-Catalog/catalog.json"


def download(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read()


def release_fields(release, package):
    tag = release["tag_name"]
    version = tag.removeprefix("v")
    asset = f"{PLUGIN}-{version}-win-x64.snipplugin"
    url = f"https://github.com/{REPO}/releases/download/{tag}/{asset}"
    digest = hashlib.sha256(package).hexdigest()
    if release.get("draft") or release.get("prerelease") or not any(
        item["browser_download_url"] == url and item.get("digest") == f"sha256:{digest}"
        for item in release["assets"]
    ):
        raise ValueError(f"Expected a published release asset with matching digest: {url}")
    with zipfile.ZipFile(io.BytesIO(package)) as archive:
        manifest = json.loads(archive.read("plugin.json"))
    if manifest["id"] != PLUGIN or manifest["version"] != version or manifest["architecture"] != "x64":
        raise ValueError(f"Unexpected plugin identity, version or architecture in {asset}")
    fields = {key: manifest[key] for key in ("version", "apiVersion", "minHostVersion", "architecture")}
    return dict(fields, downloadUrl=url, sha256=digest)


def verify(document, fields, source):
    entries = [item for item in document["plugins"] if item["id"].lower() == PLUGIN]
    if len(entries) != 1:
        raise ValueError(f"{source}: expected exactly one recorder entry")
    differences = [key for key, value in fields.items() if entries[0].get(key) != value]
    if differences:
        raise ValueError(f"{source}: expected {PLUGIN} {fields['version']}, update {', '.join(differences)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="also check the published catalog")
    args = parser.parse_args()
    release = json.loads(download(f"https://api.github.com/repos/{REPO}/releases/latest"))
    assets = [item for item in release["assets"] if item["name"].endswith("-win-x64.snipplugin")]
    if len(assets) != 1:
        raise ValueError("Expected one x64 plugin in the latest stable release")
    fields = release_fields(release, download(assets[0]["browser_download_url"]))
    verify(json.loads((ROOT / "catalog.json").read_bytes()), fields, "catalog.json")
    if args.pages:
        verify(json.loads(download(PAGES)), fields, PAGES)
    print(f"Verified {PLUGIN} {fields['version']} {fields['sha256']}")


if __name__ == "__main__":
    main()
