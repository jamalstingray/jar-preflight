# jar-preflight

Check a Paper or Bukkit server's plugin directory before a restart. This command reads
the metadata inside each JAR without launching Java, extracting files or contacting
a registry. Use it after copying a new build or restoring a backup.

```console
$ jar-preflight ./plugins
Chat.jar  Chat 3.2
Vault-1.jar  Vault 1.7
Vault-2.jar  Vault 1.8
[duplicate] Vault-1.jar  Vault also provided by Vault-2.jar
[missing] Chat.jar  Chat requires LuckPerms
3 JARs checked, 2 findings
```

Here, move the stale Vault build out of the directory, check the plugin's documented
LuckPerms requirement, then repeat the command. The tool never changes the folder.

## Install

Use Python 3.10 or newer in a virtual environment. Install the
[0.1.0 release](https://github.com/jamalstingray/jar-preflight/releases/tag/v0.1.0)
and point the command at your plugin directory.

```sh
python -m pip install https://github.com/jamalstingray/jar-preflight/releases/download/v0.1.0/jar_preflight-0.1.0-py3-none-any.whl
jar-preflight ./plugins
jar-preflight --platform bukkit ./plugins
jar-preflight --json ./plugins > report.json
```

To install from a local checkout, run `python -m pip install .` in the repository root.

## What it checks

- Scans only top-level `.jar` files, including uppercase extensions. Old copies
  under backup directories and files ending in `.jar.off` are ignored.
- Uses [plugin.yml](https://docs.papermc.io/paper/dev/plugin-yml/) for Bukkit
  dependencies and `provides` aliases. Missing `softdepend` entries are fine.
- In the default Paper mode, prefers [paper-plugin.yml](https://docs.papermc.io/paper/dev/getting-started/paper-plugins/)
  when both descriptors exist. It checks required bootstrap and server dependencies.
  A dependency is required unless explicitly marked `required: false`.
- Reports missing names, conflicting providers, malformed descriptors, unreadable
  archives and common mod markers in a plugin directory. Descriptors over 256 KiB
  are skipped with a finding. Names are compared exactly.

This is a static inventory. It cannot verify bytecode, server compatibility, load
order, loader-specific alias precedence or whether a plugin is safe to run. A
duplicate provider is a prompt to inspect both files.

## In a build

Exit status **0** means the checks passed. **1** means at least one finding. **2**
means the directory could not be scanned or contained no JARs. With `--json`, exits
0 and 1 return a JSON object with `plugins` and `findings` arrays. Each finding has
a `code`, `file` and human-readable `message`. Usage errors go to stderr.

## Development

```sh
python -m pip install ".[dev]"
python -m pytest -q
ruff check .
ruff format --check .
```

Tests assemble miniature JARs in temporary directories. For a bug report, include
the platform and a minimal descriptor that reproduces it. Leave private server files
and paid plugins out of the report.

MIT licensed. The initial implementation, documentation and tests were generated with
OpenAI Codex.
