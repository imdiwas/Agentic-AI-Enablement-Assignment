"""Build and push the two container images, then record their tags for Terraform.

    python scripts/build_images.py            # build what changed, push, write tags
    python scripts/build_images.py --force    # rebuild even if the tag already exists

Images:
  agent      layer3-agent-runtime          linux/arm64  (AgentCore Runtime runs ARM64)
  embedding  layer4-rag/embedding-service  linux/amd64  (Lambda container, x86_64)

Tags are a hash of the build context, so an unchanged image is not rebuilt and
Terraform only updates the runtime or Lambda when the code changed. Tags are
written to infrastructure/terraform/images.auto.tfvars.json, which Terraform
loads automatically. Needs Docker Desktop running and the ECR repositories
created (terraform apply -target=aws_ecr_repository.agent -target=aws_ecr_repository.embedding).

Docker authenticates to ECR through docker-credential-ecr-login (shipped with
Docker Desktop), which this script registers in ~/.docker/config.json. It uses
the same AWS credentials as this script, so set AWS_PROFILE if you need a
non-default profile.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, TF_DIR, aws_session, die, tfvars  # noqa: E402

IMAGES = {
    "agent": {"context": ROOT / "layer3-agent-runtime", "platform": "linux/arm64", "suffix": "agent", "var": "agent_image_tag"},
    "embedding": {"context": ROOT / "layer4-rag" / "embedding-service", "platform": "linux/amd64", "suffix": "embedding", "var": "embedding_image_tag"},
}
SKIP = {"__pycache__", "tests", ".pytest_cache"}


def context_hash(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(p for p in path.rglob("*") if p.is_file() and not (SKIP & set(p.relative_to(path).parts)) and p.suffix != ".pyc"):
        digest.update(str(file.relative_to(path)).replace("\\", "/").encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()[:12]


def run(cmd: list[str], **kwargs) -> None:
    print("  $ " + " ".join(cmd))
    if subprocess.run(cmd, **kwargs).returncode != 0:
        die(f"command failed: {cmd[0]} {cmd[1] if len(cmd) > 1 else ''}")


def ca_bundle_secret() -> list[str]:
    """Build-secret args for a CA bundle, so pip in the build can get through a
    TLS-inspecting proxy such as Cloudflare WARP. The bundle must be a full one
    (public CAs + the proxy's root). Uses SSL_CERT_FILE or REQUESTS_CA_BUNDLE,
    else ~/.certs/ca-bundle.pem. Returns no args if none exists.
    """
    for candidate in (os.environ.get("SSL_CERT_FILE"), os.environ.get("REQUESTS_CA_BUNDLE"), Path.home() / ".certs" / "ca-bundle.pem"):
        if candidate and Path(candidate).is_file():
            print(f"Passing CA bundle {candidate} to the builds as secret ca_bundle")
            return ["--secret", f"id=ca_bundle,src={candidate}"]
    return []
def use_ecr_credential_helper(registry: str) -> bool:
    """Make Docker get ECR tokens from docker-credential-ecr-login for this registry.

    The helper fetches a fresh token on each push, so no `docker login` is needed
    and no password is stored. This also avoids Windows Credential Manager, which
    rejects ECR tokens longer than 2560 bytes ("The stub received bad data").
    Returns False if the helper is not installed.
    """
    if not shutil.which("docker-credential-ecr-login"):
        return False
    config_path = Path(os.environ.get("DOCKER_CONFIG") or Path.home() / ".docker") / "config.json"
    config = json.loads((config_path.read_text(encoding="utf-8") if config_path.exists() else "").strip() or "{}")
    helpers = config.setdefault("credHelpers", {})
    if helpers.get(registry) != "ecr-login":
        helpers[registry] = "ecr-login"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(config, indent="\t") + "\n", encoding="utf-8")
        print(f"  registered docker-credential-ecr-login for {registry} in {config_path}")
    # Fail now rather than after a long build if the helper cannot get a token.
    probe = subprocess.run(["docker-credential-ecr-login", "get"], input=registry.encode(), capture_output=True)
    if probe.returncode != 0:
        die(f"docker-credential-ecr-login could not get a token for {registry}: "
            f"{(probe.stderr or probe.stdout).decode(errors='replace').strip()}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--only", choices=sorted(IMAGES))
    args = parser.parse_args()

    if not shutil.which("docker"):
        die("docker is not on PATH")
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        die("Docker is not running - start Docker Desktop")
    prefix = tfvars().get("name_prefix")
    if not prefix:
        die("name_prefix is not set in infrastructure/terraform/terraform.tfvars")

    ecr = aws_session(tfvars().get("aws_region")).client("ecr")
    auth = ecr.get_authorization_token()["authorizationData"][0]
    registry = auth["proxyEndpoint"].replace("https://", "")
    if use_ecr_credential_helper(registry):
        print(f"Docker will authenticate to {registry} with docker-credential-ecr-login")
    else:
        user, password = base64.b64decode(auth["authorizationToken"]).decode().split(":", 1)
        run(["docker", "login", "--username", user, "--password-stdin", registry], input=password.encode(), stdout=subprocess.DEVNULL)

    tags_file = TF_DIR / "images.auto.tfvars.json"
    tags = json.loads(tags_file.read_text()) if tags_file.exists() else {}
    secret = ca_bundle_secret()

    for name, image in IMAGES.items():
        if args.only and name != args.only:
            continue
        repo = f"{prefix.lower()}-keystoneliving-{image['suffix']}"
        try:
            uri = ecr.describe_repositories(repositoryNames=[repo])["repositories"][0]["repositoryUri"]
        except ecr.exceptions.RepositoryNotFoundException:
            die(f"ECR repository {repo} not found. Run: terraform apply -target=aws_ecr_repository.agent -target=aws_ecr_repository.embedding")
        tag = f"v-{context_hash(image['context'])}"
        exists = bool(ecr.batch_get_image(repositoryName=repo, imageIds=[{"imageTag": tag}])["images"])
        print(f"\n[{name}] {uri}:{tag}")
        if exists and not args.force:
            print("  already in ECR, skipping build")
        else:
            run(["docker", "buildx", "build", "--platform", image["platform"], "--provenance=false", *secret,
                 "-t", f"{uri}:{tag}", "--push", str(image["context"])])
        tags[image["var"]] = tag

    tags_file.write_text(json.dumps(tags, indent=2) + "\n")
    print(f"\nWrote {tags_file.relative_to(ROOT)}: {tags}")
    print("Next: cd infrastructure/terraform && terraform apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
