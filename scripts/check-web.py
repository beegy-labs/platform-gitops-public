#!/usr/bin/env python3
"""Compare the rendered files with responses from distinct replicas through a real TLS listener."""
import argparse
import collections
import http.client
import re
import ssl
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import yaml


def read_site(url):
    endpoint = urlsplit(url)
    if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username is not None
            or endpoint.password is not None or endpoint.path not in {"", "/"}
            or endpoint.query or endpoint.fragment or endpoint.port not in {None, 443}):
        raise SystemExit("Use a plain HTTPS origin on port 443")
    return endpoint.hostname


def render(root, client):
    result = subprocess.check_output([client, "kustomize", root], timeout=30)
    objects = [o for o in yaml.safe_load_all(result) if o]
    (app,) = [o for o in objects if o["kind"] == "Deployment"]
    (content,) = [o for o in objects if o["kind"] == "ConfigMap" and "gitops-check.txt" in o["data"]]
    return app["spec"]["replicas"], content["data"]


def sample(host, path, expected, context):
    conn = http.client.HTTPSConnection(host, timeout=8, context=context)
    try:
        conn.request("GET", path, headers={"Connection": "close", "Cache-Control": "no-cache"})
        response = conn.getresponse()
        if response.status != 200 or response.read(len(expected) + 1) != expected:
            raise SystemExit(f"Wrong response for {path} (HTTP {response.status})")
        return response.getheader("X-VKS-Replica", "")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--directory", type=Path, default=Path("apps/web"))
    parser.add_argument("--kubectl", default="kubectl")
    parser.add_argument("--requests", type=int, choices=range(2, 101), metavar="2-100", default=24)
    opts = parser.parse_args()
    host = read_site(opts.origin)
    desired, content = render(opts.directory, opts.kubectl)
    ctx = ssl.create_default_context()
    for path, key in [("/", "index.html"), ("/vks-check.txt", "vks-check.txt")]:
        sample(host, path, content[key].encode(), ctx)
    seen = collections.Counter()
    for _ in range(opts.requests):
        replica = sample(host, "/gitops-check.txt", content["gitops-check.txt"].encode(), ctx)
        if not re.fullmatch(r"[a-z0-9]{5}", replica):
            raise SystemExit("Missing replica marker")
        seen[replica] += 1
    print("HTTPS verified. Matching responses per replica", dict(seen))
    if len(seen) != desired:
        raise SystemExit(f"Observed {len(seen)} of {desired} replicas. Check the rollout and caching.")


if __name__ == "__main__":
    main()
