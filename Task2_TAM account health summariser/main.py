#!/usr/bin/env python3
"""
CLI: python main.py --account-id ACC-3847 [--format markdown|json] [--json-out path] [--no-cache]
"""
import argparse
import json
import sys

from src.brief_generator import generate_brief, render_markdown
from src.data_loader import AccountNotFoundError
from src.llm_client import LLMError


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a TAM account health brief.")
    parser.add_argument("--account-id", required=True, help="e.g. ACC-3847")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--json-out", help="Optional path to also write the raw JSON brief.")
    parser.add_argument("--no-cache", action="store_true", help="Bypass the determinism cache and force a fresh LLM call.")
    args = parser.parse_args()

    try:
        brief = generate_brief(args.account_id, use_cache=not args.no_cache)
    except AccountNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except LLMError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    from src.brief_generator import _brief_to_dict
    brief_dict = _brief_to_dict(brief)

    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump(brief_dict, f, indent=2, sort_keys=True)
        print(f"Wrote JSON brief to {args.json_out}", file=sys.stderr)

    if args.format == "json":
        print(json.dumps(brief_dict, indent=2, sort_keys=True))
    else:
        print(render_markdown(brief))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
