"""Generate the endpoint inventory from the committed, strict OpenAPI artifact."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    spec = json.loads((ROOT / "docs/openapi.json").read_text())
    lines = [
        "# Final API reference",
        "",
        "Generated from `docs/openapi.json`; regenerate with `python scripts/export_openapi.py && python scripts/export_api_reference.py`. The schema contains complete field types, bounds, file-upload media types, parameters, response schemas and error envelopes. See REACT_INTEGRATION_GUIDE.md for complete request flows and browser/player security. Existing domain documents remain detailed policy references.",
        "",
        "All API paths are versioned under `/api/v1/`. JWT authentication and optional anonymous access follow the security column; staff routes additionally require role permission and MFA as described in MODERATION_API.md. Django Admin is an OTP/CSRF-protected administrative surface, not a React API. No private media filesystem paths are public API inputs.",
        "",
        "| Method | Path | Security | Request schema | Response codes |",
        "|---|---|---|---|---|",
    ]
    count = 0
    for path, item in spec["paths"].items():
        for method, operation in item.items():
            if method not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                continue
            count += 1
            security = operation.get("security", [])
            auth = " / ".join("+".join(v) if v else "anonymous" for v in security) or "anonymous"
            if "/staff/" in path:
                auth += "; staff policy"
            requests = []
            for kind, content in operation.get("requestBody", {}).get("content", {}).items():
                schema = content.get("schema", {})
                requests.append(
                    kind
                    + ": "
                    + schema.get("$ref", schema.get("type", "structured")).split("/")[-1]
                )
            lines.append(
                f"| {method.upper()} | `{path}` | {auth} | "
                + ("; ".join(requests) or "none")
                + " | "
                + ", ".join(operation["responses"])
                + " |"
            )
    lines.insert(2, f"**{count} documented API operations.**")
    artifact = ROOT / "docs/FINAL_API_REFERENCE.md"
    text = "\n".join(lines) + "\n"
    if args.check:
        if not artifact.exists() or artifact.read_text() != text:
            raise SystemExit("API reference drift; regenerate from OpenAPI")
    else:
        artifact.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
