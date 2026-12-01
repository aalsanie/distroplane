"""Verify that Gradle Plugin Portal publication remains explicitly authorized."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/gradle-plugin-publish.yml"
BUILD = ROOT / "gradle-plugin/build.gradle.kts"


class GradlePublishWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.build = BUILD.read_text(encoding="utf-8")

    def test_publication_only_runs_on_explicit_confirmed_dispatch(self):
        self.assertIn("  workflow_dispatch:", self.workflow)
        self.assertNotIn("  push:", self.workflow)
        self.assertNotIn("  schedule:", self.workflow)
        self.assertIn("$CONFIRMATION\" != 'PUBLISH'", self.workflow)
        self.assertIn("refs/heads/main", self.workflow)
        self.assertIn("gradle-plugin/v${VERSION}", self.workflow)
        self.assertIn("git cat-file -t FETCH_HEAD", self.workflow)

    def test_published_commit_is_tested_and_unchanged_after_approval(self):
        self.assertIn('actions/workflows/ci.yml/runs?event=push&branch=main&head_sha=', self.workflow)
        self.assertIn('git merge-base --is-ancestor "$source_sha" "$main_sha"', self.workflow)
        self.assertIn('git merge-base --is-ancestor "$SOURCE_SHA" "$main_sha"', self.workflow)
        self.assertIn('git checkout --detach "$SOURCE_SHA"', self.workflow)
        self.assertIn('"$(git rev-parse HEAD)"', self.workflow)
        self.assertIn('ref: ${{ needs.preflight.outputs.source_sha }}', self.workflow)
        self.assertIn('Reverify immutable release source after approval', self.workflow)
        self.assertIn("git ls-remote origin refs/heads/main", self.workflow)

    def test_requires_review_and_keeps_credentials_out_of_preflight(self):
        self.assertIn("environments/gradle-plugin", self.workflow)
        self.assertIn(".can_admins_bypass == false", self.workflow)
        self.assertIn("name: gradle-plugin", self.workflow)
        # Plugin Portal publishing must create a deployment so GitHub App
        # environment protection rules can run before granting credentials.
        preflight, publication = self.workflow.split("  publish:\n", 1)
        self.assertNotIn("deployment: false", self.workflow)
        self.assertIn("    environment:\n      name: gradle-plugin\n      deployment: true", publication)
        before_publish, publish = self.workflow.split("  publish:\n", 1)
        self.assertNotIn("secrets.GRADLE_PUBLISH_", before_publish)
        self.assertIn("secrets.GRADLE_PUBLISH_KEY", publish)
        self.assertIn("secrets.GRADLE_PUBLISH_SECRET", publish)
        self.assertIn("cancel-in-progress: false", self.workflow)

    def test_both_adapters_require_the_stable_native_archives(self):
        gate = 'scripts/github-release-gate.py plugin-cli --repo "$GITHUB_REPOSITORY" --tag "v$cli_version"'
        preflight, publish = self.workflow.split("  publish:\n", 1)
        self.assertLess(preflight.index('git checkout --detach "$SOURCE_SHA"'), preflight.index(gate))
        self.assertLess(publish.index(gate), publish.index("secrets.GRADLE_PUBLISH_KEY"))
        for job in (preflight, publish):
            self.assertIn("getCliVersion().convention", job)
        maven = (WORKFLOW.parent / "maven-central-stage.yml").read_text(encoding="utf-8")
        self.assertLess(maven.index("--print-cli-version"), maven.index(gate))

    def test_validation_is_before_publication_and_coverage_remains_strict(self):
        preflight, publication = self.workflow.split("  publish:\n", 1)
        self.assertIn("gradle -p gradle-plugin clean check --no-daemon", preflight)
        self.assertNotIn("publishPlugins", preflight)
        self.assertIn("gradle -p gradle-plugin publishPlugins --validate-only --no-daemon", publication)
        self.assertIn("gradle -p gradle-plugin publishPlugins --no-daemon", publication)
        self.assertLess(publication.index("publishPlugins --validate-only"),
                        publication.index("publishPlugins --no-daemon"))
        self.assertIn("GRADLE_PUBLISH_KEY", publication)
        self.assertIn("GRADLE_PUBLISH_SECRET", publication)
        self.assertIn('minimum = "0.9001".toBigDecimal()', self.build)
        self.assertIn('counter = "BRANCH"', self.build)
        self.assertIn('counter = "LINE"', self.build)

    def test_publication_identity_and_compatibility(self):
        self.assertIn('id("com.gradle.plugin-publish") version "2.2.1"', self.build)
        self.assertIn('providers.environmentVariable("DISTROPLANE_GRADLE_PLUGIN_VERSION")', self.build)
        self.assertIn('"1.1.0-SNAPSHOT"', self.build)
        self.assertIn('id = "io.github.aalsanie.distroplane"', self.build)
        self.assertIn('configurationCache = false', self.build)
        self.assertIn('isolatedProjects = false', self.build)
        self.assertIn('website = "https://github.com/aalsanie/distroplane"', self.build)
        self.assertIn('vcsUrl = "https://github.com/aalsanie/distroplane"', self.build)


if __name__ == "__main__":
    unittest.main()
