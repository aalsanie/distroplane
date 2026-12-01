"""Check that user-facing documentation links stay valid."""
import json
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'(?<!!)\[[^\]]+\]\(([^\s)]+)(?:\s+"[^"]*")?\)')


def markdown_files():
    for name in ("README.md", "SECURITY.md", "CONTRIBUTING.md"):
        yield ROOT / name
    for folder in ("docs", "providers", "maven-plugin", "gradle-plugin"):
        yield from sorted((ROOT / folder).rglob("*.md"))


class DocumentationTest(unittest.TestCase):
    def test_documented_publication_reader(self):
        guide = (ROOT / "docs/compatibility.md").read_text(encoding="utf-8")
        snippet, = re.findall(r"(?ms)^```python\n(.*?)^```$", guide)
        namespace = {}
        exec(compile(snippet, "docs/compatibility.md", "exec"), namespace)
        read = namespace["recorded_publications"]
        cases = json.loads((ROOT / "tests/consumer/release-guidance-cases.json").read_bytes())["cases"]
        published = next(case["state"] for case in cases if case["name"] == "published")
        noop = next(case["state"] for case in cases if case["name"] == "zero-operation")
        plan = {"outputSchemaVersion": "1", "planId": "plan-acceptance", "targets": 1, "operations": 1}
        result = {"outputSchemaVersion": "1", "approved": True, "plan": plan, "run": published}
        self.assertEqual(read(result, 0), 1)
        self.assertEqual(read({**result, "plan": {**plan, "operations": 0,
                              "targets": len(noop["targets"])}, "run": noop}, 0), 0)
        self.assertEqual(read({"outputSchemaVersion": "1", "approved": False, "plan": plan}, 0), 0)
        for invalid in ({"approved": False}, {"outputSchemaVersion": "2"},
                        {"plan": {**plan, "outputSchemaVersion": "2"}}, {"run": {**published, "planId": "other"}},
                        {"plan": {**plan, "operations": 2}}, {"plan": {**plan, "targets": 0}},
                        {"run": {**published, "outputSchemaVersion": "2"}}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                read({**result, **invalid}, 0)
        for field in ("targets", "operations"):
            for state in ("NEW_STATE", None, []):
                records = [*published[field], {**published[field][0], "state": state}]
                with self.subTest(field=field, state=state), self.assertRaisesRegex(ValueError, "unknown"):
                    read({**result, "plan": {**plan, field: 2}, "run": {**published, field: records}}, 0)
        with self.assertRaises(ValueError):
            read({}, 1)

    def test_provider_authoring_example(self):
        guide = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
        command = next(line for line in guide.splitlines() if line.startswith("printf "))
        sender, reader = command.split(" | ", 1)
        program, fixture = shlex.split(reader)
        self.assertEqual(program, "python3")
        _, _, message = shlex.split(sender)
        result = subprocess.run([sys.executable, ROOT / fixture], input=message + "\n",
                                text=True, capture_output=True, check=True, timeout=10)
        response = json.loads(result.stdout)
        self.assertEqual((response["operation"], response["requestId"], response["status"]),
                         ("describe", json.loads(message)["requestId"], "ok"))
        self.assertIn("reconcile", response["payload"]["capabilities"])

    def test_local_links(self):
        for source in markdown_files():
            fenced = False
            for line_number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith("```"):
                    fenced = not fenced
                    continue
                if fenced:
                    continue
                for match in LINK.finditer(line):
                    url = urlsplit(match.group(1))
                    if url.scheme or url.netloc or not url.path:
                        continue
                    target = (source.parent / unquote(url.path)).resolve()
                    with self.subTest(file=str(source.relative_to(ROOT)), line=line_number, link=match.group(1)):
                        self.assertTrue(target.is_relative_to(ROOT) and target.is_file())

    def test_release_examples_use_project_version(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^[0-9]+\.[0-9]+\.[0-9]+$")
        expected = {
            "README.md": (r"(?m)^\s+version: ([0-9]+\.[0-9]+\.[0-9]+)$", 1),
            "docs/github-actions.md": (r"(?m)^\s+version: ([0-9]+\.[0-9]+\.[0-9]+)$", 2),
            "docs/windows-installer.md": (r"-Version ([0-9]+\.[0-9]+\.[0-9]+)", 2),
            "docs/release-verification.md": (r"install-linux\.py --version ([0-9]+\.[0-9]+\.[0-9]+)", 1),
        }
        for name, (pattern, count) in expected.items():
            with self.subTest(file=name):
                contents = (ROOT / name).read_text(encoding="utf-8")
                self.assertEqual(re.findall(pattern, contents), [version] * count)
        windows = (ROOT / "docs/windows-installer.md").read_text(encoding="utf-8")
        self.assertIn(f"$env:VERSION = '{version}'", windows)
        linux = (ROOT / "docs/release-verification.md").read_text(encoding="utf-8")
        self.assertIn(f"/v{version}/scripts/install-linux.py", linux)
        # Setup lives once in README; adapter guides own detailed usage.
        contents = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"<cliVersion>([^<]+)</cliVersion>", contents), [version])
        self.assertEqual(re.findall(r"cliVersion = '([^']+)'", contents), [version])
        self.assertEqual(re.findall(r"<artifactId>distroplane-maven-plugin</artifactId>\s*<version>([^<]+)</version>", contents), ["1.1.0"])
        self.assertEqual(re.findall(r"id 'io\.github\.aalsanie\.distroplane' version '([^']+)'", contents), ["1.1.0"])

    def test_action_examples_use_reviewed_immutable_refs(self):
        for name, count in (("README.md", 1), ("docs/github-actions.md", 2)):
            contents = (ROOT / name).read_text(encoding="utf-8")
            refs = re.findall(r"uses: aalsanie/distroplane@([^\s]+)", contents)
            self.assertEqual(len(refs), count)
            for ref in refs:
                self.assertRegex(ref, r"^[0-9a-f]{40}$")
            self.assertIn("approve: 'true'", contents)
            self.assertIn("credential-mappings: npm-publish=NPM_TOKEN", contents)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/action-smoke.yml").read_text(encoding="utf-8")
        snippet = re.search(r"(?ms)^```yaml\n(.*?)^```$", readme).group(1)
        for line in snippet.splitlines():
            value = line.strip().removeprefix("- ")
            if value.startswith(("uses:", "version:", "command:", "approve:", "credential-mappings:")):
                self.assertIn(value, workflow)
        for adapter in ("maven-plugin", "gradle-plugin"):
            guide = (ROOT / adapter / "README.md").read_text(encoding="utf-8")
            self.assertIn("../README.md#" + adapter, guide)
        contents = (ROOT / "docs/github-actions.md").read_text(encoding="utf-8")
        for name in ("run-id", "recovery-plan-id", "recovery-artifact-id"):
            self.assertIn(name + ": ${{ needs.publish.outputs.", contents)

    def test_readme_starts_with_install_and_publish(self):
        contents = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("brew install aalsanie/tap/distroplane", contents)
        self.assertIn("distroplane init", contents)
        self.assertIn("distroplane publish", contents)
        self.assertIn("distroplane resume", contents)


if __name__ == "__main__":
    unittest.main()
