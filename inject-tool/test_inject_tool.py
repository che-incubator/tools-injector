"""Tests for inject-tool kubeconfig token resolution (issue #250)."""
import importlib.util
import os
import sys

import pytest


def _load_inject_tool():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inject-tool.py")
    spec = importlib.util.spec_from_file_location("inject_tool", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


inject_tool = _load_inject_tool()

SAMPLE = """apiVersion: v1
kind: Config
current-context: prod
clusters:
- name: c1
  cluster:
    server: https://example.com
contexts:
- name: prod
  context:
    cluster: c1
    user: alice
- name: dev
  context:
    cluster: c1
    user: bob
users:
- name: alice
  user:
    token: "alice-secret"
- name: bob
  user:
    token: bob-secret
"""


def test_parse_returns_current_context_and_sections():
    cfg = inject_tool._parse_kubeconfig_yaml(SAMPLE)
    assert cfg["current-context"] == "prod"
    assert [c["name"] for c in cfg["contexts"]] == ["prod", "dev"]
    assert cfg["contexts"][0]["context"]["user"] == "alice"
    assert {u["name"]: u["user"]["token"] for u in cfg["users"]} == {
        "alice": "alice-secret",
        "bob": "bob-secret",
    }


def test_parse_single_quotes():
    cfg = inject_tool._parse_kubeconfig_yaml("current-context: 'dev'\n")
    assert cfg["current-context"] == "dev"


def test_parse_double_quotes():
    cfg = inject_tool._parse_kubeconfig_yaml('current-context: "dev"\n')
    assert cfg["current-context"] == "dev"


def test_parse_list_marker_indented_under_key():
    text = "users:\n  - name: alice\n    user:\n      token: t\n"
    cfg = inject_tool._parse_kubeconfig_yaml(text)
    assert cfg["users"][0]["user"]["token"] == "t"


def test_parse_scalar_empty_value_is_none():
    cfg = inject_tool._parse_kubeconfig_yaml("current-context:\n")
    assert cfg["current-context"] is None


def test_parse_skips_full_line_comments():
    text = "# header\ncurrent-context: prod\n# outro\n"
    cfg = inject_tool._parse_kubeconfig_yaml(text)
    assert cfg["current-context"] == "prod"


def test_parse_sequence_plain_scalar_with_url():
    cfg = inject_tool._parse_kubeconfig_yaml("hosts:\n- https://x.io\n")
    assert cfg["hosts"] == ["https://x.io"]
