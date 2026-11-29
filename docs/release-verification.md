# Install and verify Distroplane

For Homebrew or WinGet, use the [quick install](../README.md#install). Windows also has [x64 and ARM64 MSI installers](windows-installer.md).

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
2. Verify the archive against the checksum and repository attestation. On Linux, set `archive` to the downloaded filename and run:

   ```sh
   sha256sum --check --ignore-missing SHA256SUMS
   gh attestation verify "$archive" --repo aalsanie/distroplane --signer-workflow aalsanie/distroplane/.github/workflows/release.yml
   ```

3. Unpack into a user-owned directory. Keep `bin/` and `libexec/` together and run `bin/distroplane version` (Windows uses `bin/distroplane.exe`). Homebrew and WinGet publication also need Git.

## Release maintainers

Run the existing rehearsal on the candidate commit and review the native install, recovery and signing results. The CLI and Java plugins have independent release workflows. See [CLI](../.github/workflows/release.yml), [Maven](../maven-plugin/README.md#plugin-publication), and [Gradle](../.github/workflows/gradle-plugin-publish.yml).
