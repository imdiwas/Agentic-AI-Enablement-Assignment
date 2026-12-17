"""Shared helpers for the KEYSAI scripts: Terraform outputs and AWS sessions."""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TF_DIR = ROOT / "infrastructure" / "terraform"


def die(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


@functools.lru_cache(maxsize=1)
def tfvars() -> dict:
    """Simple key = "value" / number / bool reader for terraform.tfvars."""
    values = {}
    path = TF_DIR / "terraform.tfvars"
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r'^\s*([a-z_]+)\s*=\s*("([^"]*)"|[0-9.]+|true|false)\s*(#.*)?$', line)
        if match:
            values[match.group(1)] = match.group(3) if match.group(3) is not None else match.group(2)
    return values


@functools.lru_cache(maxsize=1)
def tf_outputs() -> dict:
    if not shutil.which("terraform"):
        die("terraform is not on PATH")
    proc = subprocess.run(["terraform", f"-chdir={TF_DIR}", "output", "-json"], capture_output=True, text=True)
    if proc.returncode != 0:
        die(f"terraform output failed: {proc.stderr.strip()}")
    outputs = {k: v["value"] for k, v in json.loads(proc.stdout or "{}").items()}
    if not outputs:
        die("no Terraform outputs yet - run `terraform apply` in infrastructure/terraform first")
    return outputs


def region() -> str:
    try:
        return tf_outputs()["region"]
    except SystemExit:
        return tfvars().get("aws_region", "eu-central-1")


def aws_session(region_name: str | None = None):
    import boto3

    return boto3.Session(region_name=region_name or region())
