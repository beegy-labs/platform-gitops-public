#!/usr/bin/env python3
"""Prepare only the pinned Helm executable and Argo CD chart. No kubeconfig needed."""
import hashlib
import json
import platform
import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
PINS = json.loads((ROOT / "bootstrap/versions.json").read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url, sha, target):
    if target.is_file() and digest(target) == sha:
        return
    with TemporaryDirectory(dir=CACHE) as tmp:
        partial = Path(tmp) / "download"
        subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                        "--proto", "=https", "--proto-redir", "=https", "--max-time", "240",
                        "--retry", "3", "--output", partial, url], check=True)
        if digest(partial) != sha:
            raise SystemExit(f"SHA-256 mismatch for {target.name}")
        partial.replace(target)


def prepare():
    CACHE.mkdir(exist_ok=True, mode=0o700)
    helm, argo = PINS["helm"], PINS["argo_cd"]
    local = (platform.system(), platform.machine())
    if local not in {("Darwin", "arm64"), ("Linux", "x86_64")}:
        raise SystemExit("Use an arm64 Mac or an amd64 Linux runner")
    for arch in (["linux-amd64", "darwin-arm64"] if local[0] == "Darwin" else ["linux-amd64"]):
        archive = CACHE / f"helm-v{helm['version']}-{arch}.tar.gz"
        fetch("https://get.helm.sh/" + archive.name, helm[arch], archive)
        binary = CACHE / arch / "helm"
        binary.parent.mkdir(exist_ok=True)
        with tarfile.open(archive, "r:gz") as tar, TemporaryDirectory(dir=CACHE) as tmp:
            tmpfile = Path(tmp) / "helm"
            with tar.extractfile(f"{arch}/helm") as src, tmpfile.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            if arch == "linux-amd64" and digest(tmpfile) != helm["linux-amd64-binary"]:
                raise SystemExit("Unexpected host executable")
            tmpfile.chmod(0o700)
            tmpfile.replace(binary)
        print("verified", archive.name)
    release = "argo-cd-" + argo["chart"]
    fetch(f"https://github.com/argoproj/argo-helm/releases/download/{release}/{release}.tgz",
          argo["sha256"], CACHE / "argo.tgz")
    print("verified", release)


if __name__ == "__main__":
    prepare()
