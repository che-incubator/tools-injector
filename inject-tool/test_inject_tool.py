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


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    return str(p)


KC_TWO_USERS = """current-context: prod
contexts:
- name: prod
  context:
    user: bob
- name: dev
  context:
    user: alice
users:
- name: alice
  user:
    token: alice-token
- name: bob
  user:
    token: bob-token
"""

def test_resolver_picks_token_of_current_context_user(tmp_path):
    kc = _write(tmp_path, "config", KC_TWO_USERS)
    assert inject_tool._kubeconfig_token([kc]) == "bob-token"

def test_resolver_ignores_non_user_token_keys(tmp_path):
    text = """current-context: prod
contexts:
- name: prod
  context:
    user: bob
users:
- name: bob
  user:
    auth-provider:
      config:
        id-token: should-not-match
        refresh-token: should-not-match
"""
    kc = _write(tmp_path, "config", text)
    assert inject_tool._kubeconfig_token([kc]) is None

def test_resolver_ignores_nested_auth_provider_tokens(tmp_path):
    text = """current-context: prod
contexts:
- name: prod
  context:
    user: bob
users:
- name: bob
  user:
    auth-provider:
      config:
        token: nested-decoy
    token: real-token
"""
    kc = _write(tmp_path, "config", text)
    assert inject_tool._kubeconfig_token([kc]) == "real-token"

def test_resolver_quoted_token(tmp_path):
    kc = _write(tmp_path, "config", KC_TWO_USERS.replace("bob-token", '"quoted-bob"'))
    assert inject_tool._kubeconfig_token([kc]) == "quoted-bob"

def test_resolver_colon_separated_first_file_wins(tmp_path):
    a = _write(tmp_path, "a", KC_TWO_USERS)                      # current-context: prod → bob-token
    b = _write(tmp_path, "b", KC_TWO_USERS.replace("prod", "dev", 1))
    assert inject_tool._kubeconfig_token([a, b]) == "bob-token"  # a wins

def test_resolver_merge_first_file_wins_for_users(tmp_path):
    a = _write(tmp_path, "a", "users:\n- name: bob\n  user:\n    auth-provider:\n      config:\n        id-token: nope\n")
    b = _write(tmp_path, "b", KC_TWO_USERS)
    # 'a' defines current-context? No — a has no current-context, so b's applies (first-file-wins per key,
    # missing keys fall through to later files). b's bob lacks... no: b HAS bob-token, but a already won
    # the 'bob' user slot → no token.
    assert inject_tool._kubeconfig_token([a, b]) is None

def test_resolver_empty_token_is_unusable(tmp_path):
    kc = _write(tmp_path, "config", KC_TWO_USERS.replace("bob-token", ""))
    assert inject_tool._kubeconfig_token([kc]) is None

def test_resolver_current_context_falls_through_files(tmp_path):
    a = _write(tmp_path, "a", "users:\n- name: bob\n  user:\n    token: bob-token\n")
    b = _write(tmp_path, "b", """current-context: prod
contexts:
- name: prod
  context:
    user: bob
""")
    assert inject_tool._kubeconfig_token([a, b]) == "bob-token"

def test_resolver_contexts_shadow_first_file_wins(tmp_path):
    a = _write(tmp_path, "a", """contexts:
- name: prod
  context:
    user: alice
users:
- name: alice
  user:
    token: alice-token
""")
    b = _write(tmp_path, "b", """current-context: prod
contexts:
- name: prod
  context:
    user: bob
users:
- name: bob
  user:
    token: bob-token
""")
    assert inject_tool._kubeconfig_token([a, b]) == "alice-token"

def test_resolver_skips_missing_files(tmp_path):
    missing = str(tmp_path / "missing")
    valid = _write(tmp_path, "config", KC_TWO_USERS)
    assert inject_tool._kubeconfig_token([missing, valid]) == "bob-token"

def test_resolver_only_missing_files_returns_none(tmp_path):
    missing = str(tmp_path / "missing")
    assert inject_tool._kubeconfig_token([missing]) is None
