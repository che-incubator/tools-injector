#!/usr/bin/env python3
"""Tests for validate-dashboard-registry.py."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("validate-dashboard-registry.py")
_spec = importlib.util.spec_from_file_location("vdr", SCRIPT)
vdr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vdr)

INJECT = {"tools": {
    "opencode": {"pattern": "init", "binary": "opencode"},
    "gemini-cli": {"pattern": "bundle", "binary": "gemini"},
}}
PROVIDERS = [{"id": "p"}]


def tool(**kw):
    base = {
        "providerId": "p",
        "name": "T",
        "binary": "opencode",
        "pattern": "init",
        "injectorImage": "quay.io/x/opencode:next",
        "arch": ["amd64"],
    }
    base.update(kw)
    return dict(base)


class ValidateTest(unittest.TestCase):
    def check(self, tools, providers=PROVIDERS, inject=INJECT):
        return vdr.validate(inject, {"providers": providers, "tools": tools})

    def test_multi_pattern_same_slug_is_valid(self):
        self.assertEqual(self.check([
            tool(arch=["amd64", "arm64"]),
            tool(pattern="bundle", arch=["s390x", "ppc64le"]),
        ]), [])

    def test_every_slug_must_keep_the_cli_pattern(self):
        errors = self.check([tool(pattern="bundle", arch=["amd64"])])
        self.assertTrue(any("inject-tool pattern 'init'" in e for e in errors), errors)

    def test_multiple_entries_require_arch_lists(self):
        without_arch = tool()
        del without_arch["arch"]
        errors = self.check([without_arch, tool(pattern="bundle", arch=["amd64"])])
        self.assertTrue(any("must declare arch" in e for e in errors), errors)

    def test_overlapping_arch_lists_are_rejected(self):
        errors = self.check([tool(), tool(pattern="bundle", arch=["amd64"])])
        self.assertTrue(any("overlap" in e for e in errors), errors)

    def test_arch_must_be_a_non_empty_list_of_strings(self):
        for arch in ("amd64", None, [], [1]):
            with self.subTest(arch=arch):
                self.assertEqual(self.check([tool(arch=arch)]), ["opencode: arch must be a non-empty list"])

    def test_unsupported_arch_is_rejected(self):
        self.assertEqual(self.check([tool(arch=["riscv64"])]), ["opencode: unsupported arch 'riscv64'"])

    def test_arch_aliases_overlap(self):
        for alias, canonical in (("aarch64", "arm64"), ("x86_64", "amd64")):
            with self.subTest(alias=alias):
                errors = self.check([tool(arch=[alias]), tool(pattern="bundle", arch=[canonical])])
                self.assertEqual(errors, ["opencode: arch lists overlap between dashboard entries"])

    def test_unknown_provider_is_rejected(self):
        errors = self.check([tool(providerId="missing")])
        self.assertTrue(any("unknown provider" in e for e in errors), errors)

    def test_binary_mismatch_is_rejected(self):
        errors = self.check([tool(binary="other")])
        self.assertTrue(any("binary mismatch" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
