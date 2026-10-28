"""HITL test for Serena's direct MCP code-navigation operations.

Run manually with:
    AVALON_RUN_HITL_INTEGRATION=1 PYTHONPATH=tests/integration \
      ./.venv/bin/python -m pytest tests/integration/test_serena_mcp.py -v -s
"""

import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from hitl_tests import HITL_SKIP_REASON, activate_hitl_tests, is_hitl_tests_active

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
REQUIRED_TOOLS = {"find_symbol", "find_referencing_symbols"}
REFERENCE_LINE_PATTERN = re.compile(r">\s*(\d+):")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not is_hitl_tests_active(), reason=HITL_SKIP_REASON),
]


def _tool_result_json(result: Any) -> Any:
    if result.is_error:
        raise RuntimeError(f"Serena tool call failed: {result.content!r}")
    return json.loads(result.content[0].text)


def _iter_references(references: Any) -> Iterable[dict[str, Any]]:
    for relative_path, symbols_by_kind in references.items():
        for symbol_kind, symbols in symbols_by_kind.items():
            for symbol in symbols:
                location = symbol.get("body_location")
                context = symbol.get("content_around_reference")
                reference_line = REFERENCE_LINE_PATTERN.search(context)

                yield {
                    "relative_path": relative_path,
                    "symbol_kind": symbol_kind,
                    "name_path": symbol.get("name_path"),
                    "body_location": location,
                    "reference_line": int(reference_line.group(1)),
                    "content_around_reference": context,
                }



@pytest.mark.asyncio
async def test_serena_locates_avalon_state_and_its_references() -> None:
    parameters = StdioServerParameters(
        command="serena",
        args=[
            "start-mcp-server",
            "--context",
            "codex",
            "--project",
            str(REPOSITORY_ROOT),
        ],
    )

    async with stdio_client(parameters) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            available_tools = {tool.name for tool in (await session.list_tools()).tools}
            missing_tools = REQUIRED_TOOLS - available_tools
            if missing_tools:
                raise RuntimeError(
                    f"Serena does not provide required tools: {sorted(missing_tools)}"
                )

            used_tools = ["tools/list"]
            if "activate_project" in available_tools:
                response = await session.call_tool(
                    "activate_project", {"project": str(REPOSITORY_ROOT)}
                )
                if response.is_error:
                    raise RuntimeError(f"Error from too call: {response.content}")
                used_tools.append("activate_project")

            definitions = _tool_result_json(
                await session.call_tool(
                    "find_symbol",
                    {"name_path_pattern": "AvalonState", "max_matches": -1},
                )
            )

            used_tools.append("find_symbol")

            all_references: list[dict[str, Any]] = []
            for definition in definitions:
                references = _tool_result_json(
                    await session.call_tool(
                        "find_referencing_symbols",
                        {
                            "name_path": definition["name_path"],
                            "relative_path": definition["relative_path"],
                            "max_answer_chars": -1,
                        },
                    )
                )
                all_references.extend(_iter_references(references))
            used_tools.append("find_referencing_symbols")

    report = {
        "definitions": definitions,
        "reference_count": len(all_references),
        "references": all_references,
        "used_mcp_tools": used_tools,
        "status": "passed" if all_references else "failed_no_references",
    }
    print(json.dumps(report, indent=2))
    assert all_references, "Serena resolved AvalonState but returned no references."


if __name__ == "__main__":
    activate_hitl_tests()
    pytest.main([__file__, "-v", "-s", "--capture=no"])
