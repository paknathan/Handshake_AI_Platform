"""
The Kubernetes files, checked as code. The lab's rules for them (names carry the p05 prefix, no secrets in the files, resources
and replicas set, services find each other by name, Kafka and the images match the code) are tests, so they cannot drift.
Each test renders the real kustomize output (`kubectl kustomize`), exactly what would be applied to a cluster.
"""
import functools
import pathlib
import re
import shutil
import subprocess

import pytest
import yaml

from messaging import topics
from workers.registry import WORKERS

ROOT = pathlib.Path(__file__).resolve().parents[2]
K8S = ROOT / "k8s"
NAMESPACE = "p05-handshake"
APIS = {"student": 9054, "company": 9055, "job": 9056, "application": 9057, "event": 9058, "assistant": 9059}

pytestmark = pytest.mark.skipif(shutil.which("kubectl") is None, reason="kubectl is not installed")


@functools.lru_cache(maxsize=None)
def render(overlay: str) -> tuple:
    out = subprocess.run(["kubectl", "kustomize", str(K8S / overlay)], capture_output=True, text=True, check=True).stdout
    return tuple(doc for doc in yaml.safe_load_all(out) if doc)


def of_kind(overlay: str, kind: str) -> list[dict]:
    return [d for d in render(overlay) if d["kind"] == kind]


def named(overlay: str, kind: str, name: str) -> dict:
    return next(d for d in of_kind(overlay, kind) if d["metadata"]["name"] == name)


def containers(doc: dict) -> list[dict]:
    spec = doc["spec"]
    pod = spec["template"]["spec"] if doc["kind"] != "CronJob" else spec["jobTemplate"]["spec"]["template"]["spec"]
    return pod["containers"]


def memory_bytes(text: str) -> int:
    n, unit = re.fullmatch(r"(\d+)(Mi|Gi)", str(text)).groups()
    return int(n) * (1024 ** 2 if unit == "Mi" else 1024 ** 3)


OVERLAYS = ["base", "overlays/local", "overlays/aws"]
WORKLOADS = ("Deployment", "StatefulSet", "Job")


# ---------- naming ----------

@pytest.mark.parametrize("overlay", OVERLAYS)
def test_every_resource_is_named_with_the_pair_prefix_and_lives_in_the_p05_namespace(overlay):
    for doc in render(overlay):
        assert doc["metadata"]["name"].startswith("p05-"), f"{doc['kind']} {doc['metadata']['name']} lacks the p05 prefix"
        if doc["kind"] not in ("Namespace", "StorageClass"):
            assert doc["metadata"]["namespace"] == NAMESPACE, f"{doc['kind']} {doc['metadata']['name']} is not in {NAMESPACE}"
    assert [d["metadata"]["name"] for d in of_kind(overlay, "Namespace")] == [NAMESPACE]


# ---------- secrets ----------

@pytest.mark.parametrize("overlay", OVERLAYS)
def test_no_secret_and_no_password_is_written_in_the_rendered_manifests(overlay):
    assert of_kind(overlay, "Secret") == []
    suspicious = re.compile(r"PASSWORD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY", re.I)
    for doc in render(overlay):
        if doc["kind"] in WORKLOADS:
            for c in containers(doc):
                for env in c.get("env", []):
                    if suspicious.search(env["name"]):
                        assert "valueFrom" in env and "value" not in env, f"{doc['metadata']['name']}: {env['name']} must come from a Secret"
        if doc["kind"] == "ConfigMap":
            assert not [k for k in doc["data"] if suspicious.search(k)], "a ConfigMap must not hold secrets"


def test_the_only_secret_file_in_the_repo_is_a_placeholder_template():
    for path in K8S.rglob("*.y*ml"):
        for doc in yaml.safe_load_all(path.read_text()):
            if doc and doc.get("kind") == "Secret":
                assert path.name == "secrets.example.yaml" and set(doc["stringData"].values()) == {"REPLACE_ME"}, path


# ---------- resources, replicas, probes ----------

@pytest.mark.parametrize("overlay", OVERLAYS)
def test_every_container_declares_cpu_and_memory_requests_and_limits(overlay):
    for doc in render(overlay):
        if doc["kind"] in WORKLOADS:
            for c in containers(doc):
                res = c.get("resources", {})
                for part in ("requests", "limits"):
                    assert {"cpu", "memory"} <= set(res.get(part, {})), f"{doc['metadata']['name']}/{c['name']} lacks {part}"


@pytest.mark.parametrize("overlay", ["base", "overlays/aws"])
def test_the_user_facing_services_run_more_than_one_copy(overlay):
    for name in [f"p05-{n}-svc" for n in APIS] + ["p05-frontend", "p05-application-worker"]:
        assert named(overlay, "Deployment", name)["spec"]["replicas"] >= 2, name


def test_the_laptop_overlay_runs_one_copy_of_everything():
    for doc in of_kind("overlays/local", "Deployment"):
        assert doc["spec"]["replicas"] == 1, doc["metadata"]["name"]


def test_every_web_service_has_readiness_and_liveness_probes_and_runs_as_non_root():
    for name in [f"p05-{n}-svc" for n in APIS] + ["p05-frontend"]:
        for c in containers(named("base", "Deployment", name)):
            assert "readinessProbe" in c and "livenessProbe" in c, name
    for name in [f"p05-{n}-svc" for n in APIS] + [f"p05-{n}-worker" for n in WORKERS]:
        doc = named("base", "Deployment", name)
        assert doc["spec"]["template"]["spec"]["securityContext"]["runAsNonRoot"] is True, name


def test_web_pods_keep_serving_briefly_when_they_are_told_to_stop():
    """Otherwise a request that was already on its way to a pod that is being replaced is dropped (found by killing a pod under load)."""
    for name in [f"p05-{n}-svc" for n in APIS] + ["p05-frontend"]:
        hook = containers(named("base", "Deployment", name))[0]["lifecycle"]["preStop"]["exec"]["command"]
        assert hook[0] == "sleep", name


def test_the_whole_system_fits_on_two_16_gb_nodes():
    """Memory the pods ask for (requests), counting every copy; the long-running pods only (jobs finish and go)."""
    total = 0
    for doc in render("overlays/aws"):
        if doc["kind"] in ("Deployment", "StatefulSet"):
            total += doc["spec"]["replicas"] * sum(memory_bytes(c["resources"]["requests"]["memory"]) for c in containers(doc))
    assert total <= 18 * 1024 ** 3, f"requests total {total / 1024 ** 3:.1f} GiB"


# ---------- services find each other by name ----------

def service_ports(overlay: str) -> dict:
    return {s["metadata"]["name"]: {p["port"] for p in s["spec"]["ports"]} for s in of_kind(overlay, "Service")}


def test_every_service_selects_pods_that_exist():
    labels = [w["spec"]["template"]["metadata"]["labels"] for k in ("Deployment", "StatefulSet") for w in of_kind("base", k)]
    for svc in of_kind("base", "Service"):
        assert any(svc["spec"]["selector"].items() <= l.items() for l in labels), svc["metadata"]["name"]  # noqa: E741


def test_the_gateway_routes_to_services_that_exist_with_the_right_ports():
    template = (ROOT / "frontend" / "nginx.conf.template").read_text()
    upstreams = set(re.findall(r"http://(p05-[a-z]+-svc)\$\{P05_DNS_SUFFIX\}:(\d+);", template))
    assert {name for name, _ in upstreams} == {f"p05-{n}-svc" for n in APIS}
    ports = service_ports("base")
    for name, port in upstreams:
        assert int(port) in ports[name], f"nginx sends to {name}:{port}"
    env = {e["name"]: e["value"] for e in containers(named("base", "Deployment", "p05-frontend"))[0]["env"]}
    assert env["P05_DNS_SUFFIX"] == f".{NAMESPACE}.svc.cluster.local"      # nginx needs full names in Kubernetes


def test_the_config_points_at_services_and_ports_that_exist():
    config = named("base", "ConfigMap", "p05-config")["data"]
    ports = service_ports("base")
    for key in ("STUDENT_SERVICE_URL", "JOB_SERVICE_URL", "EVENT_SERVICE_URL", "OLLAMA_HOST"):
        host, port = re.fullmatch(r"http://([\w-]+):(\d+)", config[key]).groups()
        assert int(port) in ports[host], key
    assert int(config["MONGO_PORT"]) in ports[config["MONGO_HOST"]]
    host, port = config["KAFKA_BOOTSTRAP_SERVERS"].split(":")
    assert int(port) in ports[host]


@pytest.mark.parametrize("name,port", APIS.items())
def test_each_service_listens_on_the_port_its_dockerfile_exposes(name, port):
    dockerfile = (ROOT / "backend" / "docker" / f"Dockerfile.{name}").read_text()
    assert f"EXPOSE {port}" in dockerfile
    deployment = named("base", "Deployment", f"p05-{name}-svc")
    assert containers(deployment)[0]["ports"][0]["containerPort"] == port
    assert port in service_ports("base")[f"p05-{name}-svc"]


# ---------- matches the code ----------

def test_the_topic_job_creates_exactly_the_topics_the_code_uses():
    job = named("base", "Job", "p05-kafka-init")
    script = containers(job)[0]["args"][0]
    listed = re.search(r"for topic in ([^;]+); do", script).group(1).split()
    assert sorted(listed) == sorted(topics.ALL)


def test_there_is_one_deployment_per_worker_the_code_defines():
    for key, spec in WORKERS.items():
        deployment = named("base", "Deployment", f"p05-{key}-worker")
        env = {e["name"]: e.get("value") for e in containers(deployment)[0]["env"]}
        assert env["WORKER"] == key and containers(deployment)[0]["image"] == "p05-worker", key


def test_kafka_is_only_reachable_inside_the_cluster():
    kafka = named("base", "StatefulSet", "p05-kafka")
    env = {e["name"]: e["value"] for e in containers(kafka)[0]["env"]}
    assert env["KAFKA_ADVERTISED_LISTENERS"] == "INTERNAL://p05-kafka:9092" and "EXTERNAL" not in env["KAFKA_LISTENERS"]
    assert all(s["spec"].get("type", "ClusterIP") == "ClusterIP" for s in of_kind("base", "Service"))


def test_kafka_data_is_mounted_from_a_sub_folder_of_its_disk():
    # An EBS disk has a lost+found folder at its root and Kafka refuses to start with it in its data directory
    # (found on AWS; a laptop cluster's storage does not have it, so only this test catches a regression).
    kafka = named("base", "StatefulSet", "p05-kafka")
    mount = next(m for m in containers(kafka)[0]["volumeMounts"] if m["name"] == "data")
    assert mount.get("subPath"), "mount a sub-folder of the disk, not its root"


# ---------- images and storage ----------

def test_the_aws_overlay_uses_placeholders_for_the_registry_and_version():
    images = {c["image"] for k in ("Deployment",) for d in of_kind("overlays/aws", k) for c in containers(d)}
    ours = {i for i in images if "p05-" in i}
    assert ours and all(re.fullmatch(r"ECR_REGISTRY/p05-[a-z]+:IMAGE_TAG", i) for i in ours), ours
    assert {i.split("/")[1].split(":")[0] for i in ours} == {f"p05-{n}" for n in (*APIS, "worker", "frontend")}


def test_the_laptop_overlay_uses_locally_built_images_and_no_ollama_pod():
    images = {c["image"] for d in of_kind("overlays/local", "Deployment") for c in containers(d)}
    assert {i for i in images if i.startswith("p05-")} == {f"p05-{n}:dev" for n in (*APIS, "worker", "frontend")}
    assert not [d for d in render("overlays/local") if "ollama" in d["metadata"]["name"]]


def test_the_aws_overlay_exposes_only_the_website_and_puts_disks_on_ebs():
    public = [s["metadata"]["name"] for s in of_kind("overlays/aws", "Service") if s["spec"].get("type") == "LoadBalancer"]
    assert public == ["p05-frontend"]
    for sts in ("p05-mongo", "p05-kafka"):
        assert named("overlays/aws", "StatefulSet", sts)["spec"]["volumeClaimTemplates"][0]["spec"]["storageClassName"] == "p05-gp3"
    assert named("overlays/aws", "PersistentVolumeClaim", "p05-ollama-models")["spec"]["storageClassName"] == "p05-gp3"
    assert named("overlays/aws", "StorageClass", "p05-gp3")["provisioner"] == "ebs.csi.aws.com"
