"""Exercise the actual adapter with a staged archive or a clean public installation."""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "maven-plugin/examples/npm"


@contextmanager
def consumer_workspace():
    directory = tempfile.TemporaryDirectory(prefix="distroplane-consumer-")
    try:
        yield Path(directory.name)
    finally:
        for attempt in range(31):
            try:
                directory.cleanup()
                break
            except PermissionError as error:
                if getattr(error, "winerror", None) not in (32, 33) or attempt == 30:
                    raise
                time.sleep(1)


def fixture(project):
    project.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(EXAMPLE / "distroplane.json", project / "distroplane.json")
    raw = b'{"name":"distroplane-consumer-smoke","version":"1.2.3"}'
    with tarfile.open(project / "package.tgz", "w:gz") as archive:
        member = tarfile.TarInfo("package/package.json")
        member.size = len(raw)
        archive.addfile(member, io.BytesIO(raw))


def verify(adapter, stage, plugin_version, source, source_root, work):
    project = work / "project"
    fixture(project)
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source_root, text=True).strip() != source:
        raise ValueError("adapter checkout differs from the requested source")
    package = source_root / f"{adapter}-plugin/src/main/java/io/github/aalsanie/distroplane" / adapter
    if adapter == "maven":
        defaults = (package / "AbstractDistroplaneMojo.java").read_text(encoding="utf-8")
        pin = r'property\s*=\s*"distroplane\.cliVersion"\s*,\s*defaultValue\s*=\s*"([0-9.]+)"'
    else:
        defaults = (package / "DistroplanePlugin.java").read_text(encoding="utf-8")
        pin = r'getCliVersion\(\)\.convention\("([0-9.]+)"\)'
    default_version, = re.findall(pin, defaults)
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", default_version):
        raise ValueError("unexpected default CLI version")
    env = os.environ.copy()
    home = work / "dependencies"
    if stage:
        metadata = json.loads((stage / "RELEASE-METADATA.json").read_bytes())
        if metadata["commit"] != source[:12]:
            raise ValueError("staged native release was built from another revision")
        version = metadata["version"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?", version):
            raise ValueError("unexpected staged CLI version")
        env.update(DISTROPLANE_CANDIDATE_DIR=str(stage), DISTROPLANE_CANDIDATE_VERSION=version,
                   DISTROPLANE_CANDIDATE_CACHE=str(home / "distroplane/cli"))
    else:
        version = default_version
        url = f"https://github.com/aalsanie/distroplane/releases/download/v{version}/RELEASE-METADATA.json"
        with urllib.request.urlopen(url, timeout=45) as response:
            metadata = json.load(response)
    if metadata["schemaVersion"] != "2" or metadata["version"] != version:
        raise ValueError("unexpected native release metadata")

    def run(command, cwd=project):
        subprocess.run(command, cwd=cwd, env=env, check=True, timeout=900)

    tool = shutil.which("mvn" if adapter == "maven" else "gradle")
    if not tool:
        raise ValueError(f"{adapter} executable unavailable")
    if adapter == "maven":
        command = [tool, "-B", "-ntp", f"-Dmaven.repo.local={home}"]
        if stage:
            pom = source_root / "maven-plugin/pom.xml"
            plugin_version = ET.parse(pom).getroot().findtext("{*}version")
            # Full CI owns the aggregate JaCoCo threshold. This run selects one archive test.
            run([*command, "-f", str(pom), "-Dtest=NativeBootstrapTest#installsStagedCandidate",
                 "-Djacoco.skip=true", "install"])
            if version != default_version:
                command.append(f"-Ddistroplane.cliVersion={version}")
        shutil.copyfile(EXAMPLE / "pom.xml", project / "pom.xml")
        goal = f"io.github.aalsanie:distroplane-maven-plugin:{plugin_version}"
        run([*command, "-o" if stage else "-U", f"-Ddistroplane.plugin.version={plugin_version}",
             goal + ":validate", goal + ":plan"])
    else:
        command = [tool, "--no-daemon", "--gradle-user-home", str(home)]
        if stage:
            plugin = source_root / "gradle-plugin"
            build = (plugin / "build.gradle.kts").read_text(encoding="utf-8")
            plugin_version, = re.findall(r'DISTROPLANE_GRADLE_PLUGIN_VERSION"\)\.orElse\("([^"]+)"\)', build)
            env["DISTROPLANE_GRADLE_PLUGIN_VERSION"] = plugin_version
            run([*command, "-p", str(plugin), "test", "--tests", "*.NativeBootstrapTest.installsStagedCandidate",
                 "--rerun-tasks", "--no-build-cache"])
            command.extend(["--offline", "--include-build", str(plugin)])
        # Gradle's offline dependency metadata is scoped to the repository used by the included build.
        repository = "mavenCentral()" if stage else "gradlePluginPortal()"
        (project / "settings.gradle").write_text(f"pluginManagement {{ repositories {{ {repository} }} }}\n"
                                                "rootProject.name = 'release-consumer'\n", encoding="utf-8")
        build = f"plugins {{ id 'io.github.aalsanie.distroplane' version '{plugin_version}' }}\n"
        if version != default_version:
            build += f"distroplane {{ cliVersion = '{version}' }}\n"
        (project / "build.gradle").write_text(build, encoding="utf-8")
        run([*command, "distroplaneValidate", "distroplanePlan"])

    cache, = (home / "distroplane/cli" / version).glob("*/sha256-*")
    os_name, arch = cache.parent.name.split("-")
    archive_name = f"distroplane_{version}_{os_name}_{arch}" + (".zip" if os_name == "windows" else ".tar.gz")
    asset, = [item for item in metadata["assets"] if item["name"] == archive_name]
    digest = (cache / "archive.sha256").read_text().strip()
    if cache.name != "sha256-" + digest or digest != asset["sha256"]:
        raise ValueError("the adapter cache differs from the release archive identity")
    if stage:
        with (stage / archive_name).open("rb") as archive:
            if hashlib.file_digest(archive, "sha256").hexdigest() != digest:
                raise ValueError("staged archive digest mismatch")
    cli = cache / "bin" / ("distroplane.exe" if os_name == "windows" else "distroplane")
    identity = json.loads(subprocess.check_output([cli, "version", "--json"], cwd=project, timeout=15))
    if identity["version"] != version or identity["commit"] != metadata["commit"]:
        raise ValueError("installed CLI identity differs from release metadata")
    plan_file, = (project / ".distroplane/plans").glob("*.json")
    plan = json.loads(plan_file.read_bytes())
    if ([op["provider"]["name"] for op in plan["operations"]] != ["npm"]
            or plan["planId"] != plan_file.stem):
        raise ValueError("adapter did not save the expected npm publication plan")
    return {"mode": "staged" if stage else "public", "adapter": adapter, "pluginVersion": plugin_version,
            "adapterSource": source, "defaultCliVersion": default_version,
            "cliVersion": version, "cliCommit": identity["commit"],
            "archive": archive_name, "archiveSha256": digest, "planId": plan["planId"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fixture").add_argument("project", type=Path)
    consumer = sub.add_parser("verify")
    consumer.add_argument("--adapter", choices=("maven", "gradle"), required=True)
    mode = consumer.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stage", type=Path)
    mode.add_argument("--published-version")
    consumer.add_argument("--source", required=True)
    consumer.add_argument("--source-root", type=Path, default=ROOT)
    consumer.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "fixture":
        fixture(args.project)
    else:
        if not re.fullmatch("[a-f0-9]{40}", args.source) or (
                args.published_version and not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.published_version)):
            parser.error("expected full source SHA and numeric published version")
        with consumer_workspace() as work:
            result = verify(args.adapter, args.stage.resolve() if args.stage else None,
                            args.published_version, args.source, args.source_root.resolve(), work)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
