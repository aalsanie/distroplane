"""Exercise exact-revision release qualification and signed subject verification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlsplit


def script(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ci = script("check-release-ci")
provenance = script("verify-release-provenance")
consumer = script("verify-adapter-consumer")
SHA = "ab" * 20
REPO = "aalsanie/distroplane"
MATRIX = "Full release candidate matrix"
REHEARSAL = "Record non-publishing release rehearsal"


class ReleaseCITest(unittest.TestCase):
    def setUp(self):
        self.runs = {}
        self.jobs = {}

    def run_with_job(self, workflow, event, name, conclusion="success", **changes):
        identifier = len(self.jobs) + 1
        run = dict(id=identifier, run_attempt=2, head_sha=SHA, head_branch="main", event=event,
                   status="completed", conclusion="success")
        self.runs.setdefault((workflow, event), []).append({**run, **changes})
        job = dict(name=name, head_sha=SHA, status="completed", conclusion=conclusion)
        self.jobs[identifier] = job
        return job

    def pages(self, path, key):
        url = urlsplit(path)
        query = parse_qs(url.query)
        self.assertEqual(query["per_page"], ["100"])
        if key == "workflow_runs":
            self.assertEqual(query["head_sha"], [SHA])
            self.assertEqual(query["branch"], ["main"])
            self.assertEqual(query["status"], ["success"])
            return self.runs.get((url.path.split("/")[-2], query["event"][0]), [])
        self.assertEqual(key, "jobs")
        self.assertTrue(url.path.endswith("/attempts/2/jobs"))
        return [self.jobs[int(url.path.split("/")[-4])]]

    def test_full_push_qualifies_and_stable_requires_same_sha_rehearsal(self):
        self.run_with_job("ci.yml", "push", MATRIX)
        ci.qualify(REPO, SHA, False, self.pages)
        with self.assertRaisesRegex(ValueError, "REHEARSE"):
            ci.qualify(REPO, SHA, True, self.pages)
        job = self.run_with_job("release.yml", "workflow_dispatch", REHEARSAL)
        ci.qualify(REPO, SHA, True, self.pages)
        for field, value in (("head_sha", "ba" * 20), ("conclusion", "skipped"), ("name", "Release")):
            with self.subTest(field=field), mock.patch.dict(job, {field: value}), self.assertRaises(ValueError):
                ci.qualify(REPO, SHA, True, self.pages)

    def test_filtered_push_requires_a_completed_full_manual_run(self):
        self.run_with_job("ci.yml", "push", MATRIX, conclusion="skipped")
        self.run_with_job("ci.yml", "push", "Required checks")
        with self.assertRaisesRegex(ValueError, "full CI"):
            ci.qualify(REPO, SHA, False, self.pages)
        job = self.run_with_job("ci.yml", "workflow_dispatch", MATRIX)
        ci.qualify(REPO, SHA, False, self.pages)
        for field, value in (("conclusion", "failure"), ("status", "in_progress"), ("head_sha", "ba" * 20)):
            with self.subTest(field=field), mock.patch.dict(job, {field: value}), self.assertRaises(ValueError):
                ci.qualify(REPO, SHA, False, self.pages)

    def test_reject_other_source_branch_event_and_run_status(self):
        self.run_with_job("ci.yml", "workflow_dispatch", MATRIX)
        self.run_with_job("ci.yml", "push", MATRIX)
        push, = self.runs[("ci.yml", "push")]
        for field, value in (("head_sha", "ba" * 20), ("head_branch", "topic"), ("event", "pull_request"),
                             ("status", "in_progress"), ("conclusion", "failure")):
            with self.subTest(field=field), mock.patch.dict(push, {field: value}), self.assertRaisesRegex(ValueError, "push"):
                ci.qualify(REPO, SHA, False, self.pages)

    def test_github_pagination_preserves_later_jobs(self):
        pages = json.dumps([{"jobs": [{"name": "build"}]}, {"jobs": [{"name": MATRIX}]}])
        with mock.patch.object(subprocess, "check_output", return_value=pages) as gh:
            self.assertEqual(ci.api_pages("latest-attempt/jobs", "jobs"), [{"name": "build"}, {"name": MATRIX}])
        gh.assert_called_once_with(["gh", "api", "--paginate", "--slurp", "latest-attempt/jobs"], text=True)


class ProvenanceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.subjects = base / "dist"
        self.subjects.mkdir()
        (self.subjects / "RELEASE-METADATA.json").write_bytes(b"metadata")
        (self.subjects / "archive.zip").write_bytes(b"archive")
        self.bundle = base / "bundle"
        self.root = base / "root"
        self.bundle.touch()
        self.root.touch()
        self.ref = "refs/heads/main"

    def verify(self):
        return provenance.qualify(self.subjects, self.bundle, self.root, REPO, SHA, self.ref)

    def verifier(self, command, **kwargs):
        _, _, _, asset, *options = command
        flags = dict(zip(options[::2], options[1::2]))
        self.assertEqual(flags["--bundle"], str(self.bundle))
        self.assertEqual(flags["--custom-trusted-root"], str(self.root))
        self.assertEqual(flags["--repo"], REPO)
        known = Path(asset).read_bytes() in (b"archive", b"metadata")
        identity = (flags["--source-digest"], flags["--source-ref"], flags["--signer-workflow"])
        correct = identity == (SHA, self.ref, REPO + "/.github/workflows/release.yml")
        return subprocess.CompletedProcess(command, 0 if known and correct else 1, stderr="rejected")

    def test_every_subject_and_negative_control(self):
        with mock.patch.object(subprocess, "run", side_effect=self.verifier) as gh:
            report = self.verify()
        self.assertEqual(report["source"], SHA)
        self.assertEqual(len(report["rejected"]), 4)
        self.assertEqual(report["subjects"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                              for p in self.subjects.iterdir()})
        self.assertEqual(gh.call_count, 7)  # Two subjects, four rejections, one positive control.

    def test_fail_on_bad_subject_and_on_verifier_accepting_a_negative_or_crashing(self):
        asset = self.subjects / "archive.zip"
        asset.write_bytes(b"altered")
        with mock.patch.object(subprocess, "run", side_effect=self.verifier), self.assertRaisesRegex(ValueError, "archive.zip"):
            self.verify()
        asset.write_bytes(b"archive")
        for code in (0, 2):
            def bad_verifier(command, **kwargs):
                result = self.verifier(command, **kwargs)
                if result.returncode:
                    result.returncode = code
                return result
            with self.subTest(code=code), mock.patch.object(subprocess, "run", side_effect=bad_verifier):
                with self.assertRaisesRegex(ValueError, "expected verification rejection"):
                    self.verify()

    def test_staged_adapter_requires_matching_cli_and_source_before_installing(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            metadata = {"schemaVersion": "2", "version": "1.0.0", "commit": "cd" * 6}
            (self.subjects / "RELEASE-METADATA.json").write_text(json.dumps(metadata), encoding="utf-8")
            with mock.patch.object(subprocess, "check_output", return_value=SHA + "\n"), mock.patch.object(subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "another revision"):
                    consumer.verify("gradle", self.subjects, None, SHA, consumer.ROOT, work)
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
