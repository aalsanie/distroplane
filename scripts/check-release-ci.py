"""Require a complete CI matrix and, for stable tags, a rehearsal at the same SHA."""
import argparse
import json
import re
import subprocess


def api_pages(path, key):
    # gh traverses Link headers; jobs in the adapter/native matrices can span pages.
    output = subprocess.check_output(["gh", "api", "--paginate", "--slurp", path], text=True)
    return [item for page in json.loads(output) for item in page[key]]


def qualify(repo, sha, stable_tag, pages=api_pages):
    def runs(workflow, event):
        path = (f"repos/{repo}/actions/workflows/{workflow}/runs?event={event}"
                f"&branch=main&head_sha={sha}&status=success&per_page=100")
        return [run for run in pages(path, "workflow_runs")
                if run["head_sha"] == sha and run["head_branch"] == "main"
                and run["event"] == event and run["status"] == "completed"
                and run["conclusion"] == "success"]

    def passed(run, name):
        path = (f"repos/{repo}/actions/runs/{run['id']}/attempts/{run['run_attempt']}"
                "/jobs?per_page=100")
        return any(job["name"] == name and job["head_sha"] == sha
                   and job["status"] == "completed" and job["conclusion"] == "success"
                   for job in pages(path, "jobs"))

    pushes = runs("ci.yml", "push")
    if not pushes:
        raise ValueError(f"no successful main push CI for {sha}")
    if not any(passed(run, "Full release candidate matrix") for run in pushes):
        if not any(passed(run, "Full release candidate matrix") for run in runs("ci.yml", "workflow_dispatch")):
            raise ValueError(f"run full CI on main at {sha} before releasing")
    if stable_tag and not any(passed(run, "Record non-publishing release rehearsal")
                              for run in runs("release.yml", "workflow_dispatch")):
        raise ValueError(f"complete the REHEARSE workflow on main at {sha} before stable publication")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--stable-tag", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.sha) or not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error("invalid repository or full commit SHA")
    try:
        qualify(args.repo, args.sha, args.stable_tag)
    except (ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"release qualification failed: {exc}\n")
