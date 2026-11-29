# Configuration

Run `distroplane init` to generate `distroplane.json` from a prebuilt artifact. For scripts, see the [noninteractive example](cli.md).

A minimal npm example (using a package tarball created by `npm pack`):

```json
{
  "schemaVersion": "2",
  "release": {
    "id": "my-package-1.2.3",
    "artifacts": {
      "package": {"source": "dist/package.tgz"}
    }
  },
  "destinations": {
    "npm": {
      "artifact": "package",
      "options": {
        "packagePath": "dist/package.tgz",
        "registry": "https://registry.npmjs.org/",
        "authentication": {"mode": "token", "credential": "npm-publish"}
      }
    }
  }
}
```

Set `NPM_TOKEN` in your environment. To use a different account, map the credential reference to its environment variable:

```sh
distroplane doctor --credential npm-publish=RELEASE_NPM_TOKEN
```

For destination-specific fields, see [npm](../providers/npm/README.md), [SDKMAN](../providers/sdkman/README.md), [Homebrew](../providers/homebrew/README.md), and [WinGet](../providers/winget/README.md). Custom executables use the [schema-1 provider interface](architecture.md#write-a-provider).
