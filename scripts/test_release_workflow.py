"""Prevent manual release rehearsals from gaining publication privileges."""
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/release.yml"


def job(name, contents):
    pattern = rf"(?ms)^  {re.escape(name)}:\n(.*?)(?=^  [a-z][a-z-]*:\n|\Z)"
    match = re.search(pattern, contents)
    if match is None:
        raise AssertionError(f"missing workflow job: {name}")
    return match.group(1)


class ReleaseWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = WORKFLOW.read_text(encoding="utf-8")

    def test_maven_stage_requires_its_annotated_tag_on_main(self):
        workflow = (WORKFLOW.parent / "maven-central-stage.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Verify annotated plugin tag and main lineage\n", 1)[1]
        commands = textwrap.dedent(step.split("        run: |\n", 1)[1].split("      - ", 1)[0])
        bash = shutil.which("bash")
        if os.name == "nt":
            git = Path(shutil.which("git")).resolve()
            bash = git.parent.parent / "bin/bash.exe"
            if not bash.is_file():
                self.skipTest("Git Bash required for this workflow step")
        with tempfile.TemporaryDirectory() as directory:
            def git(*args):
                subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                "-c", "tag.gpgSign=false", "-c", "commit.gpgSign=false", *args],
                               cwd=directory, check=True, capture_output=True)

            def accepted(version):
                result = subprocess.run([bash, "-c", commands], cwd=directory, capture_output=True,
                                        env={**os.environ, "VERSION": version}, timeout=30)
                return result.returncode == 0

            git("init", "-b", "main")
            git("commit", "--allow-empty", "-m", "candidate")
            git("remote", "add", "origin", Path(directory).as_uri())
            for tag in ("v1.0.0", "gradle-plugin/v1.1.0", "maven-plugin/v1.1.0"):
                git("tag", "-a", tag, "-m", tag)
            self.assertTrue(accepted("1.1.0"))
            git("tag", "maven-plugin/v1.1.1")
            self.assertFalse(accepted("1.1.1"))
            git("switch", "-c", "unmerged")
            git("commit", "--allow-empty", "-m", "unmerged")
            self.assertFalse(accepted("1.1.0"))  # Checked-out commit differs.
            git("tag", "-a", "maven-plugin/v1.1.2", "-m", "unmerged")
            self.assertFalse(accepted("1.1.2"))

    def test_rehearsal_requires_main_and_confirmation(self):
        self.assertIn("workflow_dispatch:", self.content)
        self.assertIn("confirmation:", self.content)
        for name in ("windows-installer", "stage"):
            section = job(name, self.content)
            self.assertIn("REHEARSE", section)
            self.assertIn("refs/heads/main", section)
        self.assertIn("Record non-publishing release rehearsal", self.content)

    def test_publication_only_uses_tag_push(self):
        publish = job("publish", self.content)
        self.assertIn("if: ${{ github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v') }}", publish)
        self.assertNotIn("workflow_dispatch", publish)
        tap = job("homebrew-tap-update", self.content)
        self.assertIn("github.event_name == 'push'", tap)
        self.assertNotIn("workflow_dispatch", tap)
        self.assertIn("contents: write", publish)
        before_jobs = self.content.split("\njobs:", 1)[0]
        self.assertIn("contents: read", before_jobs)
        self.assertNotIn("contents: write", before_jobs)
        self.assertNotIn("id-token: write", before_jobs)

    def test_exact_source_and_native_checks(self):
        for name in ("stage", "native-install", "provenance", "adapter-candidate", "publish", "public-smoke"):
            self.assertIn("ref: ${{ github.sha }}", job(name, self.content), name)
        self.assertNotIn("ref: ${{ github.ref }}", self.content)
        self.assertIn('main_sha="$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main"', job("stage", self.content))
        self.assertIn('scripts/check-release-ci.py --repo "$GITHUB_REPOSITORY" --sha "$SHA"', job("stage", self.content))
        self.assertIn("flags+=(--stable-tag)", job("stage", self.content))
        ci = (WORKFLOW.parent / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("uses: ./.github/workflows/action-smoke.yml", ci)
        self.assertIn("uses: ./.github/workflows/gradle-plugin.yml", ci)
        self.assertIn("windows-msi-arm64, action-smoke, maven-plugin, gradle-plugin, codeql]", ci)
        self.assertIn("$version = (Get-Content VERSION -Raw).Trim()", job("native-install", self.content))
        for name in ("rehearsal-report", "publish"):
            self.assertIn("needs: [stage, native-install, provenance, adapter-candidate]", job(name, self.content))
        marker = job("full-candidate", ci)
        self.assertIn("needs: [preflight, required]", marker)
        for output in ("expensive", "maven", "gradle"):
            self.assertIn(f"needs.preflight.outputs.{output} == 'true'", marker)

    def test_provenance_precedes_publication(self):
        signing = job("provenance", self.content)
        self.assertIn("contents: read", signing)
        self.assertNotIn("contents: write", signing)
        self.assertLess(signing.index("verify-release-stage.py"), signing.index("actions/attest@"))
        self.assertLess(signing.index("verify-release-provenance.py"), signing.index("actions/upload-artifact@"))
        self.assertIn("bundle-path", signing)
        publication = job("publish", self.content)
        self.assertNotIn("id-token: write", publication)
        self.assertLess(publication.index("gh attestation verify"), publication.index("gh release create"))

    def test_release_notes_come_from_changelog(self):
        stage = job("stage", self.content)
        publish = job("publish", self.content)
        self.assertIn("python3 scripts/changelog.py", stage)
        self.assertIn("python3 scripts/changelog.py --extract", publish)
        self.assertIn("--notes-file \"$notes_file\"", publish)
        self.assertIn("## Windows MSI installer trust", publish)
        self.assertNotIn("docs/releases/", publish)

    def test_draft_release_is_verified_and_published_by_id(self):
        publish = job("publish", self.content)
        self.assertIn('scripts/github-release-gate.py check --repo "$GITHUB_REPOSITORY" --tag "$TAG"', publish)
        self.assertIn('gh release create "$TAG" dist/* --draft --verify-tag', publish)
        self.assertIn('scripts/github-release-gate.py publish --repo "$GITHUB_REPOSITORY" --tag "$TAG" --directory dist', publish)
        self.assertNotIn('releases/tags/', publish)
        self.assertNotIn('gh release edit "$TAG"', publish)
        self.assertLess(publish.index("github-release-gate.py check"),
                        publish.index('gh release create "$TAG"'))
        self.assertLess(publish.index('gh release create "$TAG"'),
                        publish.index("github-release-gate.py publish"))

    def test_public_downloads_verified_before_tap_update(self):
        consumer = job("public-smoke", self.content)
        self.assertIn("needs: publish", consumer)
        self.assertIn("github.event_name == 'push'", consumer)
        self.assertIn("gh release download", consumer)
        self.assertIn("gh attestation verify", consumer)
        self.assertIn("scripts/smoke-release-native.py", consumer)
        self.assertIn("Missing or ambiguous published checksum", consumer)
        action_ref, = re.findall(r"uses: (aalsanie/distroplane@[0-9a-f]{40})", consumer)
        self.assertIn(action_ref, (WORKFLOW.parents[2] / "README.md").read_text(encoding="utf-8"))
        self.assertIn("command: plan", consumer)
        self.assertNotIn("binary:", consumer)
        tap = job("homebrew-tap-update", self.content)
        self.assertIn("needs: [publish, public-smoke]", tap)


if __name__ == "__main__":
    unittest.main()
