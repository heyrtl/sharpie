#!/usr/bin/env python3
"""Sharpie command line utilities.

The ``secrets`` command stores cloud provider API keys on the machine running
Sharpie so the backend can use them without keys ever reaching the browser
or being written into source files.

Examples:
    python cli.py secrets set anthropic          # prompts for the key (hidden)
    python cli.py secrets set deepseek --stdin   # read the key from stdin
    python cli.py secrets list                   # names with masked values
    python cli.py secrets remove anthropic
    python cli.py secrets path
"""

import argparse
import getpass
import sys

import secret_store


def cmd_secrets_set(args) -> int:
    name = secret_store.resolve_name(args.name)
    if name is None:
        print(
            f"error: unknown secret {args.name!r}. Use a provider id "
            f"(e.g. anthropic, deepseek, openai) or one of: "
            f"{', '.join(secret_store.allowed_names())}",
            file=sys.stderr,
        )
        return 1

    if args.stdin:
        value = sys.stdin.read()
    else:
        value = getpass.getpass(f"Enter value for {name} (input is hidden): ")

    try:
        stored = secret_store.set_secret(name, value)
    except (ValueError, secret_store.SecretStoreError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"Stored {stored} in {secret_store.secrets_path()}")
    return 0


def cmd_secrets_list(args) -> int:
    path = secret_store.secrets_path()
    secrets = secret_store.read_secrets()
    if not secrets:
        print(f"No secrets stored in {path}")
        print("Store one with: python cli.py secrets set anthropic")
        return 0

    print(f"Secrets in {path}:")
    for name in sorted(secrets):
        print(f"  {name} = {secret_store.mask_value(secrets[name])}")
    return 0


def cmd_secrets_remove(args) -> int:
    try:
        removed = secret_store.remove_secret(args.name)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if removed is None:
        print(f"No stored secret for {args.name}")
        return 1
    print(f"Removed {removed} from {secret_store.secrets_path()}")
    return 0


def cmd_secrets_path(args) -> int:
    print(secret_store.secrets_path())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sharpie",
        description="Sharpie command line utilities",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    secrets = sub.add_parser(
        "secrets",
        help="Manage provider API keys stored on this machine",
        description=(
            "Store cloud provider API keys locally so Sharpie's backend can "
            "use them. Keys stay on this machine."
        ),
    )
    ssub = secrets.add_subparsers(dest="secrets_command", required=True)

    p_set = ssub.add_parser(
        "set",
        help="Store or replace a secret (prompted hidden, or read from stdin)",
    )
    p_set.add_argument(
        "name",
        help="Provider id (anthropic, openai, deepseek, ...) or setting name (ANTHROPIC_API_KEY)",
    )
    p_set.add_argument(
        "--stdin",
        action="store_true",
        help="Read the secret value from stdin instead of prompting",
    )
    p_set.set_defaults(func=cmd_secrets_set)

    p_list = ssub.add_parser("list", help="List stored secrets (values masked)")
    p_list.set_defaults(func=cmd_secrets_list)

    p_remove = ssub.add_parser(
        "remove",
        aliases=["rm", "unset"],
        help="Remove a stored secret",
    )
    p_remove.add_argument("name", help="Provider id or setting name")
    p_remove.set_defaults(func=cmd_secrets_remove)

    p_path = ssub.add_parser("path", help="Show where secrets are stored")
    p_path.set_defaults(func=cmd_secrets_path)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except secret_store.SecretStoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
