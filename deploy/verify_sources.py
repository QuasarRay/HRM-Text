"""Verify that application source bytes match pinned, unmodified upstream Git blobs.

This utility is deployment tooling, not part of HRM-Text or Robin.
The manifest uses SHA-256; expected bytes come from the Git objects of a pinned
upstream commit, rather than from filenames or a local manifest we could edit.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def git(root: Path, *args: str) -> bytes:
    result = subprocess.run(
        ["git", "-c", f"safe.directory={root.resolve()}", "-C", str(root), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout


def source_file(path: str, project: str) -> bool:
    if project == "robin":
        return True
    prefixes = ("models/", "config/", "conversion/", "evaluation/", "utils/", "scripts/", "docker/")
    root_files = {
        "dataset_new.py", "multipack_sampler.py", "pretrain.py",
        "simple_inference_engine.py", "requirements.txt",
    }
    return path.startswith(prefixes) or path in root_files


def tree_blobs(root: Path, revision: str, project: str) -> dict[str, str]:
    result = {}
    for entry in git(root, "ls-tree", "-r", "-z", revision).split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8", "surrogateescape")
        if kind == "blob" and source_file(path, project):
            result[path] = oid
    return result


def tracked_source_paths(root: Path, project: str) -> set[str]:
    paths = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {
        p.decode("utf-8", "surrogateescape")
        for p in paths.split(b"\0")
        if p and source_file(p.decode("utf-8", "surrogateescape"), project)
    }


def attest(root: Path, revision: str, project: str) -> dict:
    if not root.is_dir():
        raise ValueError(f"{project}: checkout does not exist: {root}")
    git(root, "cat-file", "-e", f"{revision}^{{commit}}")
    if project == "robin" and git(root, "rev-parse", "HEAD").decode().strip() != revision:
        raise ValueError("Robin is not checked out at the pinned upstream commit")

    blobs = tree_blobs(root, revision, project)
    current = tracked_source_paths(root, project)
    if current != set(blobs):
        missing = sorted(set(blobs) - current)
        added = sorted(current - set(blobs))
        raise ValueError(f"{project} source path mismatch; missing={missing[:10]}, added={added[:10]}")

    manifest = {}
    for name in sorted(blobs):
        expected = git(root, "cat-file", "blob", blobs[name])
        file_path = root / name
        actual = (os.readlink(file_path).encode("utf-8") if file_path.is_symlink()
                  else file_path.read_bytes())
        expected_digest = hashlib.sha256(expected).hexdigest()
        actual_digest = hashlib.sha256(actual).hexdigest()
        if actual_digest != expected_digest:
            raise ValueError(f"{project}: source mismatch at {name}")
        manifest[name] = actual_digest

    return {"upstream": revision, "files_verified": len(manifest), "sha256": manifest}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hrm", type=Path, required=True)
    parser.add_argument("--hrm-revision", required=True)
    parser.add_argument("--robin", type=Path, required=True)
    parser.add_argument("--robin-revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = {
        "hrm_text": attest(args.hrm, args.hrm_revision, "hrm"),
        "robin": attest(args.robin, args.robin_revision, "robin"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"Verified HRM-Text {output['hrm_text']['files_verified']} and "
          f"Robin {output['robin']['files_verified']} tracked source files (SHA-256).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"Upstream integrity verification FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
