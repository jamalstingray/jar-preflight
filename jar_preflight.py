"""Read-only plugin inventory and dependency checks for Minecraft server operators."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
import zlib
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

MAX_DESCRIPTOR = 256 * 1024
MOD_MARKERS = {
    "fabric.mod.json": "Fabric",
    "quilt.mod.json": "Quilt",
    "META-INF/mods.toml": "Forge",
    "META-INF/neoforge.mods.toml": "NeoForge",
}


@dataclass(frozen=True)
class Plugin:
    file: str
    descriptor: str
    name: str
    version: str
    requires: tuple[str, ...]
    provides: tuple[str, ...]


@dataclass(frozen=True)
class Finding:
    code: str
    file: str
    message: str


class DescriptorError(ValueError):
    pass


class DescriptorLoader(yaml.BaseLoader):
    """Keep scalar text intact, including version numbers and names like 'On'."""

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(node.value) != len(result):
            raise DescriptorError("duplicate YAML key")
        return result


def scalar(value: object, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DescriptorError(f"expected a non-empty value for {key}")
    return value.strip()


def names(data: dict, key: str) -> tuple[str, ...]:
    values = data.get(key, [])
    if not isinstance(values, list):
        raise DescriptorError(f"expected a list for {key}")
    return tuple(sorted({scalar(v, key) for v in values}))


def mapping(value: object, key: str) -> dict:
    if not isinstance(value, dict):
        raise DescriptorError(f"expected a mapping for {key}")
    return value


def paper_dependencies(data: dict) -> tuple[str, ...]:
    dependencies = mapping(data.get("dependencies", {}), "dependencies")
    required = set()
    for phase in ("bootstrap", "server"):
        entries = mapping(dependencies.get(phase, {}), f"dependencies.{phase}")
        for name, options in entries.items():
            name = scalar(name, "dependency name")
            options = mapping(options, f"dependencies.{phase}.{name}")
            flag = scalar(options.get("required", "true"), f"{name}.required").lower()
            if flag not in {"true", "false"}:
                raise DescriptorError(f"expected true or false for {name}.required")
            if flag == "true":
                required.add(name)
    return tuple(sorted(required))


def inspect_jar(path: Path, platform: str) -> Plugin:
    with zipfile.ZipFile(path) as jar:
        members = jar.namelist()
        descriptor = "plugin.yml"
        if platform == "paper" and "paper-plugin.yml" in members:
            descriptor = "paper-plugin.yml"
        if descriptor not in members:
            if "paper-plugin.yml" in members:
                raise DescriptorError("Paper-only plugin in a Bukkit directory")
            for marker, loader in MOD_MARKERS.items():
                if marker in members:
                    raise DescriptorError(f"{loader} mod detected. Check your mods/ directory.")
            raise DescriptorError("no plugin descriptor in the JAR root")
        if members.count(descriptor) > 1:
            raise DescriptorError(f"multiple copies of {descriptor}")
        if jar.getinfo(descriptor).file_size > MAX_DESCRIPTOR:
            raise DescriptorError(f"{descriptor} exceeds 256 KiB")
        with jar.open(descriptor) as source:
            raw = source.read(MAX_DESCRIPTOR + 1)
        if len(raw) > MAX_DESCRIPTOR:
            raise DescriptorError(f"{descriptor} exceeds 256 KiB")

    data = mapping(yaml.load(raw, Loader=DescriptorLoader), descriptor)
    name = scalar(data.get("name"), "name")
    version = scalar(data.get("version"), "version")
    scalar(data.get("main"), "main")
    requires = (
        paper_dependencies(data) if descriptor == "paper-plugin.yml" else names(data, "depend")
    )
    return Plugin(path.name, descriptor, name, version, requires, names(data, "provides"))


def audit(paths: list[Path], platform: str) -> tuple[list[Plugin], list[Finding]]:
    plugins = []
    findings = []
    providers = defaultdict(set)
    for path in sorted(paths, key=lambda p: p.name):
        try:
            plugin = inspect_jar(path, platform)
        except DescriptorError as exc:
            findings.append(Finding("descriptor", path.name, str(exc)))
            continue
        except (yaml.YAMLError, RecursionError):
            findings.append(Finding("yaml", path.name, "invalid or excessively nested YAML"))
            continue
        except (OSError, zipfile.BadZipFile, RuntimeError, EOFError, ValueError, zlib.error):
            findings.append(Finding("archive", path.name, "cannot read JAR or its descriptor"))
            continue
        plugins.append(plugin)
        for name in (plugin.name, *plugin.provides):
            providers[name].add(path.name)

    for name, files in sorted(providers.items()):
        if len(files) > 1:
            first, *others = sorted(files)
            message = f"{name} also provided by {', '.join(others)}"
            findings.append(Finding("duplicate", first, message))
    for plugin in plugins:
        for name in plugin.requires:
            if name not in providers:
                findings.append(Finding("missing", plugin.file, f"{plugin.name} requires {name}"))
    return plugins, findings


def printable(value: str) -> str:
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing plugin JARs")
    parser.add_argument("--platform", choices=("paper", "bukkit"), default="paper")
    parser.add_argument("--json", action="store_true", help="emit a machine-readable report")
    args = parser.parse_args(argv)
    try:
        paths = [p for p in args.directory.iterdir() if p.suffix.lower() == ".jar" and p.is_file()]
    except OSError as exc:
        print(f"Cannot list plugin directory: {exc}", file=sys.stderr)
        return 2
    if not paths:
        print("No JARs found. Pass the directory containing the plugin JARs.", file=sys.stderr)
        return 2
    plugins, findings = audit(paths, args.platform)
    if args.json:
        report = {"plugins": list(map(asdict, plugins)), "findings": list(map(asdict, findings))}
        print(json.dumps(report, indent=2))
    else:
        for plugin in plugins:
            print(printable(f"{plugin.file}  {plugin.name} {plugin.version}"))
        for item in findings:
            print(printable(f"[{item.code}] {item.file}  {item.message}"))
        print(f"{len(paths)} JARs checked, {len(findings)} findings")
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
