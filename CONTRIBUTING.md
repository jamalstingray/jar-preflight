# Contributing to jar-preflight

Contributions from Paper and Bukkit server operators are welcome. The goal is to make the static plugin inventory more accurate without running plugins or modifying a server's files.

## Report an issue

Before opening an issue, search existing [issues](https://github.com/jamalstingray/jar-preflight/issues) and [pull requests](https://github.com/jamalstingray/jar-preflight/pulls). For incorrect or missing findings, include:

- The jar-preflight version, Python version, operating system, and `--platform` option.
- A small synthetic `plugin.yml` or `paper-plugin.yml` example that reproduces the problem, plus the expected and actual output.
- Whether the issue still happens with the current release.

Do not upload paid plugins, production server directories, credentials, or personal data. A small archive made from scratch with the same descriptor is usually enough. If you have a feature idea, describe the server administration problem it solves before proposing an implementation.

## Develop locally

Use Python 3.10 or newer in a virtual environment:

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
ruff check .
ruff format --check .
```

Tests build miniature JAR archives in temporary directories. Add a regression test that fails before your fix and passes afterwards. Keep changes focused, maintain the read-only/offline behavior, and avoid changing published JSON or exit-code conventions without discussing compatibility first.

## Submit a pull request

Explain the real problem, the change, how you verified it, and any limitations. Link the related issue when one exists. If you use AI assistance, disclose it and review and test the code yourself. Avoid duplicate, speculative or automated bulk contributions. Reviews and merges depend on usefulness, correctness, and maintainability, not contribution counts.

Thanks for helping make the tool more reliable.
