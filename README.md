# VKS GitOps examples

Run a two-replica web check behind a Cilium Gateway and inspect a namespace-scoped Argo CD setup. These examples assume a managed Kubernetes cluster with a working CNI, a Gateway and a workload namespace.

## Try the web check

Use a unique prefix or namespace if an application named `web` already exists. Render the base locally before connecting your own Argo CD Application to a reviewed copy of it.

```sh
kubectl kustomize apps/web
```

The Service exposes HTTP port 80 inside the cluster. Bind your authorized HTTPS listener to this Service with a single HTTPRoute in your overlay. Keep certificate handling and public address allocation with the Gateway owner. The example runs without an API token. A readiness probe checks the diagnostic response. During a rollout, each retiring Pod keeps serving for 12 seconds while endpoints change.

Use Python 3.11 or newer, PyYAML and kubectl to compare the three paths against your rendered files. Replace the example origin with your listener. The script validates TLS, opens independent connections and checks that every replica responds.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'PyYAML==6.0.3'
.venv/bin/python scripts/check-web.py https://web.example.org
```

For a customized overlay, supply `--directory` with the directory containing the Kustomization. The replica suffix in the diagnostic header identifies a Pod for this check. Replicas can share a worker.

## Review Argo CD settings

The files in `bootstrap/argocd` are examples for the `argocd` and `vmotter-workloads` namespaces. The Cilium policy restricts traffic into the control namespace. The application controller can write selected workload types. The API server has read access to those workloads. The built-in fallback project has no destinations.

To check the rendered chart locally on Linux amd64 or macOS arm64, run the following commands. The download script verifies the archive checksums in [versions.json](bootstrap/versions.json). Neither command contacts Kubernetes.

```sh
.venv/bin/python scripts/artifacts.py
.venv/bin/python scripts/test_bootstrap.py
```

Before any installation, configure your own operator access, admin credentials, read-only Git access, project and application. Keep those values outside the mirror. The supplied values expect a separately provisioned account secret. Keep the Argo CD service internal.

Read the [publication boundary](PUBLIC-MIRROR.md), [Argo CD project guidance](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) and [Kubernetes lifecycle hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) for more context.
