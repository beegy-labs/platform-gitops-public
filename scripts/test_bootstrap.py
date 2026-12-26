"""Validate the effective chart and workload grants without cluster access."""
import json
import platform
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
VALUES = ROOT / "bootstrap/argocd"
PINS = json.loads((ROOT / "bootstrap/versions.json").read_text())


class ChartTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        arch = "darwin-arm64" if platform.system() == "Darwin" else "linux-amd64"
        manifest = subprocess.check_output([
            ROOT / ".cache" / arch / "helm", "template", "argocd", ROOT / ".cache/argo.tgz",
            "--namespace", "argocd", "--kube-version", "1.38.0", "--values", VALUES / "values.yaml"
        ])
        cls.objects = {(m["kind"], m["metadata"]["name"]): m
                       for m in yaml.safe_load_all(manifest) if m}

    def test_permissions_and_service_boundary(self):
        for (kind, name), obj in self.objects.items():
            self.assertNotIn(kind, {"ClusterRole", "ClusterRoleBinding", "Ingress", "Gateway", "HTTPRoute"})
            if kind == "Service":
                self.assertEqual(obj["spec"].get("type", "ClusterIP"), "ClusterIP")
                self.assertNotIn("externalIPs", obj["spec"])
            if kind == "Secret":
                self.assertEqual(name, "argocd-cluster-in-cluster")
                conf = obj["stringData"]
                self.assertEqual(conf["namespaces"], "vmotter-workloads")
                self.assertEqual(conf["clusterResources"], "false")
                self.assertEqual(json.loads(conf["config"]), {"tlsClientConfig": {"insecure": False}})
        self.assertIn(("Secret", "argocd-cluster-in-cluster"), self.objects)

    def test_version_and_unprivileged_pods(self):
        for (kind, name), obj in self.objects.items():
            if kind not in {"Deployment", "StatefulSet", "Job"}:
                continue
            pod = obj["spec"]["template"]["spec"]
            for c in pod.get("initContainers", []) + pod["containers"]:
                if name != "argocd-redis":
                    self.assertEqual(c["image"], "quay.io/argoproj/argocd:" + PINS["argo_cd"]["version"])
                self.assertFalse(c["securityContext"]["allowPrivilegeEscalation"])
                self.assertEqual(c["securityContext"]["capabilities"]["drop"], ["ALL"])
            if name == "argocd-repo-server":
                self.assertFalse(pod["automountServiceAccountToken"])

    def test_namespace_roles(self):
        for item in yaml.safe_load_all((VALUES / "workload-access.yaml").read_text()):
            self.assertEqual(item["metadata"]["namespace"], "vmotter-workloads")
            for rule in item.get("rules", []):
                self.assertFalse(set(rule["resources"]) & {"*", "secrets", "roles", "pods/exec", "rolebindings"})
                if item["metadata"]["name"].endswith("-reader"):
                    self.assertLessEqual(set(rule["verbs"]), {"list", "get", "watch"})
            if item["kind"] == "RoleBinding" and item["metadata"]["name"].endswith("-writer"):
                self.assertEqual(item["subjects"], [{"kind": "ServiceAccount", "namespace": "argocd",
                                                     "name": "argocd-application-controller"}])

    def test_default_deny(self):
        spec = yaml.safe_load((VALUES / "default.yaml").read_text())["spec"]
        self.assertFalse(spec["sourceRepos"] or spec["destinations"])
        cm = self.objects["ConfigMap", "argocd-cm"]["data"]
        self.assertEqual(cm["users.anonymous.enabled"], "false")
        self.assertEqual(cm["exec.enabled"], "false")
        policy = yaml.safe_load((VALUES / "ingress.yaml").read_text())
        self.assertEqual(policy["metadata"]["namespace"], "argocd")
        self.assertEqual(policy["spec"]["endpointSelector"], {})
        self.assertEqual(policy["spec"]["ingress"], [
            {"fromEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": "argocd"}}]},
            {"fromEntities": ["host"]},
        ])


if __name__ == "__main__":
    unittest.main()
