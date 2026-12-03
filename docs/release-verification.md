# Install and verify Distroplane

For Homebrew, use the [quick install](../README.md#install). Windows has [x64 and ARM64 MSI installers](windows-installer.md).

## Linux

Download the installer from the same tag as the CLI. For 1.0.0, once published:

```sh
curl -fL https://raw.githubusercontent.com/aalsanie/distroplane/v1.0.0/scripts/install-linux.py -o install-linux.py
python3 install-linux.py --version 1.0.0
~/.local/bin/distroplane version
```

The installer requires Python 3.8+ and runs as your user. For offline installation, add `--offline-dir DIR` and supply the archive, `RELEASE-METADATA.json`, and `SHA256SUMS`. Use `--uninstall` to remove the managed command. Recovery files stay in your project.

## Manual archive installation

1. Download your OS/architecture archive and `SHA256SUMS` from the [same release](https://github.com/aalsanie/distroplane/releases/latest).
2. Verify the exact archive against its checksum and the intended release tag and source revision. For Linux x64, run this in Bash after downloading both files. Adjust `version` and `archive` for the intended release and platform. Continue only if the command succeeds:

   ```bash
   (
     set -euo pipefail
     version=1.0.0
     archive="distroplane_${version}_linux_amd64.tar.gz"
     repo=aalsanie/distroplane
     awk -v name="$archive" '$2 == name {print; n++} END {if (n != 1) exit 1}' SHA256SUMS |
       sha256sum --check --strict
     source=$(gh api "repos/$repo/commits/v$version" --jq .sha)
     gh attestation verify "$archive" --repo "$repo" --source-ref "refs/tags/v$version" \
       --source-digest "$source" --signer-workflow "$repo/.github/workflows/release.yml"
   )
   ```

3. Unpack into a user-owned directory. Keep `bin/` and `libexec/` together and run `bin/distroplane version` (Windows uses `bin/distroplane.exe`). Homebrew and WinGet publication also need Git.

## Release maintainers

1. On the final `main` commit, check that **Full release candidate matrix** passed. If push CI skipped it, run full CI and wait for it to pass.

   ```sh
   gh workflow run ci.yml --ref main
   ```

2. Rehearse that same commit before tagging the CLI.

   ```sh
   gh workflow run release.yml --ref main -f confirmation=REHEARSE
   ```

   Open the rehearsal's `provenance-*` artifact for the signed bundle, trust roots and results for every staged file. The verifier also rejects changed bytes, a different commit, ref and workflow. The `candidate-maven-*` and `candidate-gradle-*` reports record the archive digest, CLI revision and plan ID. The Action installer runs on all six native platforms. GitHub retains these reports for 30 days.

3. After the rehearsal passes, release the CLI first. The stable tag rechecks the tagged bytes and the pinned README Action installs the public archive. Both Java publication workflows require the public CLI archives. Follow the [Maven staging instructions](../maven-plugin/README.md#plugin-publication) and the [Gradle publication workflow](../.github/workflows/gradle-plugin-publish.yml).

4. Once each plugin is visible in its registry, run its clean consumer on Linux, macOS and Windows.

   ```sh
   gh workflow run maven-central-consumer.yml --ref main -f adapter=maven -f version=1.1.0
   gh workflow run maven-central-consumer.yml --ref main -f adapter=gradle -f version=1.1.0
   ```
