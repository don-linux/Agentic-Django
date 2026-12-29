"""Every JSON request body the API publishes is closed (AGENTS.md: extra="forbid").

A body built on Schema instead of InputSchema would ignore an unknown key
instead of refusing it, and schemathesis would not notice: it
sends unknown keys only to closed schemas. This walks every request body of
the published schema, through $ref, allOf, anyOf and oneOf, and every nested
object with properties.
"""

from typing import Any

from config.api import api

_REF_PREFIX = "#/components/schemas/"


def _open_objects(
    schema: dict[str, Any], components: dict[str, Any], where: str
) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    pending: list[tuple[dict[str, Any], str]] = [(schema, where)]
    while pending:
        node, at = pending.pop()
        ref = node.get("$ref")
        if isinstance(ref, str):
            name = ref.removeprefix(_REF_PREFIX)
            if name not in seen:
                seen.add(name)
                pending.append((components[name], f"{at} -> {name}"))
            continue
        for key in ("allOf", "anyOf", "oneOf"):
            pending.extend((part, at) for part in node.get(key, []))
        if isinstance(node.get("items"), dict):
            pending.append((node["items"], f"{at}[]"))
        properties = node.get("properties")
        if isinstance(properties, dict):
            if node.get("additionalProperties") is not False:
                problems.append(at)
            pending.extend((prop, f"{at}.{name}") for name, prop in properties.items())
    return problems


def _request_body_problems(document: dict[str, Any]) -> list[str]:
    components = document.get("components", {}).get("schemas", {})
    problems: list[str] = []
    for path, item in document["paths"].items():
        for method, operation in item.items():
            body = operation.get("requestBody")
            if not body:
                continue
            # A form or an upload is built by Ninja, which ignores an unknown field.
            if content := body["content"].get("application/json"):
                where = f"{method.upper()} {path}"
                problems += _open_objects(content["schema"], components, where)
    return problems


def test_every_published_request_body_is_closed() -> None:
    assert _request_body_problems(api.get_openapi_schema()) == []
