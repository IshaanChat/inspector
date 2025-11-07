from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, Optional

import requests


def _base_url(env_default: str = "http://localhost:8000") -> str:
    return os.getenv("MCP_URL", env_default).rstrip("/")


def _auth_header() -> Dict[str, str]:
    token = os.getenv("MCP_RPC_TOKEN")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _rpc(method: str, params: Optional[Dict[str, Any]] = None, *, url: str) -> Dict[str, Any]:
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    resp = requests.post(f"{url}/rpc", json=payload, headers=_auth_header(), timeout=30)
    resp.raise_for_status()
    return resp.json()


def _prepare_output(data: Any, *, result_only: bool) -> Any:
    if not result_only:
        return data
    if isinstance(data, dict) and data.get("jsonrpc") == "2.0":
        if "result" in data:
            return data["result"]
        if "error" in data:
            return data["error"]
    return data


def _print_obj(obj: Any, *, pretty: bool) -> None:
    if pretty:
        print(json.dumps(obj, indent=2))
    else:
        print(json.dumps(obj, separators=(",", ":")))


def cmd_initialize(url: str, *, result_only: bool, pretty: bool) -> int:
    data = _rpc("initialize", {}, url=url)
    _print_obj(_prepare_output(data, result_only=result_only), pretty=pretty)
    return 0


def cmd_list(url: str, *, result_only: bool, pretty: bool) -> int:
    data = _rpc("tools/list", {}, url=url)
    _print_obj(_prepare_output(data, result_only=result_only), pretty=pretty)
    return 0


def cmd_tools_json(url: str, *, pretty: bool) -> int:
    resp = requests.get(f"{url}/tools", timeout=30)
    resp.raise_for_status()
    _print_obj(resp.json(), pretty=pretty)
    return 0


def cmd_show(url: str, name: str, *, pretty: bool) -> int:
    resp = requests.get(f"{url}/tools", timeout=30)
    resp.raise_for_status()
    body = resp.json()
    tools = body.get("tools", {})
    if name not in tools:
        print(f"Tool not found: {name}", file=sys.stderr)
        available = sorted(list(tools.keys()))
        print("Available (sample):", ", ".join(available[:10]), file=sys.stderr)
        return 2
    _print_obj(tools[name], pretty=pretty)
    return 0


def _parse_args_value(args_str: Optional[str], args_file: Optional[str]) -> Dict[str, Any]:
    if args_str and args_file:
        raise SystemExit("Use either --args or --args-file, not both")
    if args_file:
        with open(args_file, "r", encoding="utf-8") as f:
            return json.load(f)
    if args_str:
        return json.loads(args_str)
    return {}


def cmd_call(url: str, name: str, args_str: Optional[str], args_file: Optional[str], *, result_only: bool, pretty: bool) -> int:
    arguments = _parse_args_value(args_str, args_file)
    data = _rpc("tools/call", {"name": name, "arguments": arguments}, url=url)
    _print_obj(_prepare_output(data, result_only=result_only), pretty=pretty)
    if "error" in data:
        return 3
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="MCP Inspector CLI")
    parser.add_argument("command", choices=["init", "list", "tools-json", "show", "call"], help="Inspector command")
    parser.add_argument("name", nargs="?", help="Tool name for 'show' or 'call'")
    parser.add_argument("--url", dest="url", default=_base_url(), help="Base URL (default from MCP_URL or http://localhost:8000)")
    parser.add_argument("--args", dest="args_str", help="JSON args for 'call', e.g. '{\"limit\": 2}'")
    parser.add_argument("--args-file", dest="args_file", help="Path to JSON file with args for 'call'")
    parser.add_argument("--result-only", action="store_true", help="For JSON-RPC commands, print only the 'result' (or 'error') value")
    parser.add_argument("--compact", action="store_true", help="Print compact JSON without whitespace (overrides pretty printing)")
    ns = parser.parse_args(argv)

    url = ns.url.rstrip("/")
    pretty = not ns.compact
    result_only = bool(ns.result_only)
    if ns.command == "init":
        return cmd_initialize(url, result_only=result_only, pretty=pretty)
    if ns.command == "list":
        return cmd_list(url, result_only=result_only, pretty=pretty)
    if ns.command == "tools-json":
        return cmd_tools_json(url, pretty=pretty)
    if ns.command == "show":
        if not ns.name:
            print("'show' requires a tool name", file=sys.stderr)
            return 2
        return cmd_show(url, ns.name, pretty=pretty)
    if ns.command == "call":
        if not ns.name:
            print("'call' requires a tool name", file=sys.stderr)
            return 2
        return cmd_call(url, ns.name, ns.args_str, ns.args_file, result_only=result_only, pretty=pretty)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
