"""Verify a signed GitHub Actions bundle and exercise its identity and subject checks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


def qualify(directory, bundle, trusted_root, repo, sha, ref):
    workflow = f"{repo}/.github/workflows/release.yml"

    def verify(asset, *, source=sha, source_ref=ref, signer=workflow, reject=False):
        command = ["gh", "attestation", "verify", str(asset), "--bundle", str(bundle),
                   "--custom-trusted-root", str(trusted_root), "--repo", repo,
                   "--source-digest", source, "--source-ref", source_ref, "--signer-workflow", signer]
        result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                text=True, timeout=90)
        if reject and result.returncode != 1:
            raise ValueError(f"expected verification rejection for {asset.name}, got {result.returncode}")
        if not reject and result.returncode:
            raise ValueError(f"unverified {asset.name}: {result.stderr.strip()}")

    metadata = directory / "RELEASE-METADATA.json"
    if not metadata.is_file() or not bundle.is_file() or not trusted_root.is_file():
        raise ValueError("missing release metadata, attestation bundle or trusted root")
    subjects = {}
    for asset in sorted(directory.iterdir()):
        if not asset.is_file() or asset.is_symlink():
            raise ValueError(f"unexpected staged entry {asset.name}")
        verify(asset)
        with asset.open("rb") as stream:
            subjects[asset.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    with tempfile.TemporaryDirectory() as temp:
        altered = Path(temp) / metadata.name
        altered.write_bytes(metadata.read_bytes() + b"\n")
        verify(altered, reject=True)
    wrong_sha = ("0" if sha[0] != "0" else "1") + sha[1:]
    verify(metadata, source=wrong_sha, reject=True)
    verify(metadata, source_ref="refs/heads/unqualified-candidate", reject=True)
    verify(metadata, signer=f"{repo}/.github/workflows/ci.yml", reject=True)
    verify(metadata)  # Positive control using the same verifier after the negative cases.
    return {"source": sha, "ref": ref, "workflow": workflow, "subjects": subjects,
            "rejected": ["altered artifact", "wrong source digest", "wrong source ref", "wrong workflow"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("directory", "bundle", "trusted-root", "report"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("repo", "sha", "ref"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.sha):
        parser.error("expected a full source commit")
    try:
        report = qualify(args.directory, args.bundle, args.trusted_root, args.repo, args.sha, args.ref)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"release provenance failed: {exc}\n")
