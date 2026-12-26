from __future__ import annotations

import argparse
from pathlib import Path

from .contract import _content_contract_version, content_sha, validate_content, verify_output


def _contract_version_arg(value: str) -> str:
    try:
        return _content_contract_version(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cookigram-contract")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate")
    validate.add_argument("root", type=Path)
    validate.add_argument("--allow-empty", action="store_true")
    validate.add_argument(
        "--contract-version",
        default="1.0.0",
        type=_contract_version_arg,
        help="known 1.x semantics (default: 1.0.0; Meal Composition from 1.1.0)",
    )
    hash_cmd = sub.add_parser("hash")
    hash_cmd.add_argument("root", type=Path)
    output = sub.add_parser("verify-output")
    output.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "hash":
        print(content_sha(args.root))
        return 0
    errors = (
        validate_content(args.root, args.allow_empty, contract_version=args.contract_version)
        if args.command == "validate"
        else verify_output(args.output)
    )
    if errors:
        print("\n".join(f"ERROR: {error}" for error in errors))
        return 1
    print("OK")
    return 0
