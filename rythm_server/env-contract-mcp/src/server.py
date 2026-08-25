from __future__ import annotations

import os
import re
from pathlib import Path

from mcp.server.fastmcp import FastMCP


mcp = FastMCP("env-contract-checker")

PROJECT_ROOT = Path(
    os.environ.get(
        "FRONTEND_PROJECT_ROOT",
        r"F:\path\to\frontend-project",
    )
).resolve()

IGNORED_DIRECTORIES = {
    "node_modules",
    ".git",
    ".next",
    "dist",
    "build",
    "coverage",
    ".turbo",
}

SOURCE_EXTENSIONS = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
}

ENV_PATTERNS = [
    re.compile(r"\bprocess\.env\.([A-Z_][A-Z0-9_]*)\b"),
    re.compile(r"\bimport\.meta\.env\.([A-Z_][A-Z0-9_]*)\b"),
]

ENV_DECLARATION_PATTERN = re.compile(
    r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*="
)


def ensure_project_root() -> None:
    if not PROJECT_ROOT.exists():
        raise RuntimeError(
            f"Frontend project does not exist: {PROJECT_ROOT}"
        )

    if not PROJECT_ROOT.is_dir():
        raise RuntimeError(
            f"Frontend project path is not a directory: {PROJECT_ROOT}"
        )


def is_ignored(path: Path) -> bool:
    relative_parts = path.relative_to(PROJECT_ROOT).parts

    return any(
        part in IGNORED_DIRECTORIES
        for part in relative_parts
    )


def find_source_usage() -> dict[str, list[str]]:
    usage: dict[str, list[str]] = {}

    for file_path in PROJECT_ROOT.rglob("*"):
        if not file_path.is_file():
            continue

        if is_ignored(file_path):
            continue

        if file_path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue

        try:
            content = file_path.read_text(
                encoding="utf-8",
                errors="replace",
            )
        except OSError:
            continue

        for line_number, line in enumerate(
            content.splitlines(),
            start=1,
        ):
            for pattern in ENV_PATTERNS:
                for variable_name in pattern.findall(line):
                    location = (
                        f"{file_path.relative_to(PROJECT_ROOT).as_posix()}"
                        f":{line_number}"
                    )

                    usage.setdefault(variable_name, [])

                    if location not in usage[variable_name]:
                        usage[variable_name].append(location)

    return usage


def read_env_declarations(
    filename: str = ".env.example",
) -> set[str]:
    env_path = (PROJECT_ROOT / filename).resolve()

    try:
        env_path.relative_to(PROJECT_ROOT)
    except ValueError as error:
        raise ValueError(
            "The env file must be inside the project."
        ) from error

    if not env_path.exists():
        return set()

    if not env_path.is_file():
        raise ValueError(f"Not a file: {filename}")

    declarations: set[str] = set()

    for line in env_path.read_text(
        encoding="utf-8",
        errors="replace",
    ).splitlines():
        stripped_line = line.strip()

        if not stripped_line or stripped_line.startswith("#"):
            continue

        match = ENV_DECLARATION_PATTERN.match(line)

        if match:
            declarations.add(match.group(1))

    return declarations


@mcp.tool()
def check_env_contract(
    env_file: str = ".env.example",
) -> str:
    """
    Compare environment variables used in frontend source files
    with variables declared in an env template.

    Variable values are never returned.
    """
    ensure_project_root()

    source_usage = find_source_usage()
    used_variables = set(source_usage)
    declared_variables = read_env_declarations(env_file)

    missing_variables = sorted(
        used_variables - declared_variables
    )

    unused_variables = sorted(
        declared_variables - used_variables
    )

    lines = [
        f"Project: {PROJECT_ROOT}",
        f"Environment template: {env_file}",
        "",
        f"Used in source: {len(used_variables)}",
    ]

    if used_variables:
        for variable_name in sorted(used_variables):
            locations = ", ".join(source_usage[variable_name])
            lines.append(f"- {variable_name}: {locations}")
    else:
        lines.append("- None")

    lines.extend(
        [
            "",
            f"Declared in {env_file}: {len(declared_variables)}",
        ]
    )

    if declared_variables:
        for variable_name in sorted(declared_variables):
            lines.append(f"- {variable_name}")
    else:
        lines.append("- None or file not found")

    lines.extend(
        [
            "",
            "Missing declarations:",
        ]
    )

    if missing_variables:
        for variable_name in missing_variables:
            lines.append(f"- {variable_name}")
    else:
        lines.append("- None")

    lines.extend(
        [
            "",
            "Declared but not found in source:",
        ]
    )

    if unused_variables:
        for variable_name in unused_variables:
            lines.append(f"- {variable_name}")
    else:
        lines.append("- None")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
