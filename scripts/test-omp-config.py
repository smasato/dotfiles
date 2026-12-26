"""Verify shared and profile-specific OMP settings."""

from pathlib import Path
import json
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = {
    "default": "dot_omp/private_agent/modify_private_config.yml",
    "experimental": "dot_omp/private_profiles/experimental/private_agent/modify_private_config.yml",
    "security": "dot_omp/private_profiles/security/private_agent/modify_private_config.yml",
}
# The default profile enforces its fallback chains; the others keep existing ones.
ENFORCED_DEFAULT_CHAIN = {
    "default": ["anthropic/claude-opus-5-5:high", "openai-codex/gpt-6.2-sol:high"]
}


def render(template, current, home):
    wrapper = (
        '{{- $context := deepCopy . -}}'
        '{{- $_ := set $context.chezmoi "homeDir" ' + json.dumps(str(home)) + ' -}}'
        '{{ includeTemplate ' + json.dumps(template) + ' $context | fromYaml | toJson }}'
    )
    result = subprocess.run(
        ["chezmoi", "--source", str(ROOT), "execute-template", "--with-stdin", wrapper],
        input=json.dumps(current),
        text=True,
        capture_output=True,
        check=True,
        cwd=ROOT,
    )
    return json.loads(result.stdout)


class OmpQuotaPolicyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.current = {
            "modelRoles": {
                "default": "openai-codex/gpt-6-luna:medium",
                "task": "anthropic/claude-haiku-5-5:low",
            },
            "retry": {
                "usageAwareFallback": False,
                "usageReservePct": 0,
                "usageReservePolicy": "auto",
                "maxRetries": 2,
                "modelFallback": False,
                "fallbackChains": {"default": ["openai-codex/gpt-6-luna"]},
            },
            "codexResets": {
                "autoRedeem": "yes",
                "autoRedeem5h": "yes",
                "autoRedeemWeekly": "yes",
                "expirySalvage": True,
                "keepCredits": 2,
            },
            "claudeResets": {
                "autoRedeem": "yes",
                "autoRedeem5h": "yes",
                "autoRedeemWeekly": "yes",
                "autoRedeemFable": "yes",
            },
            "input": {"confirmClear": "off", "confirmExit": "off"},
        }
        base = self.home / ".omp" / "agent" / "config.yml"
        base.parent.mkdir(parents=True)
        base.write_text(json.dumps(self.current))

    def test_existing_values_cannot_disable_quota_guards(self):
        for profile, template in TEMPLATES.items():
            with self.subTest(profile=profile):
                config = render(template, self.current, self.home)
                self.assertTrue(config["retry"]["usageAwareFallback"])
                self.assertEqual(config["retry"]["usageReservePct"], 5)
                self.assertEqual(config["retry"]["usageReservePolicy"], "confirm")
                resets = config["codexResets"]
                self.assertNotIn("autoRedeem", resets)
                self.assertEqual(resets["autoRedeem5h"], "no")
                self.assertEqual(resets["autoRedeemWeekly"], "no")
                self.assertIs(resets["expirySalvage"], False)

    def test_claude_resets_require_manual_redemption(self):
        for profile, template in TEMPLATES.items():
            for current in ({}, self.current):
                with self.subTest(profile=profile, existing=bool(current)):
                    resets = render(template, current, self.home)["claudeResets"]
                    self.assertNotIn("autoRedeem", resets)
                    for key in ("autoRedeem5h", "autoRedeemWeekly", "autoRedeemFable"):
                        self.assertEqual(resets[key], "no")

    def test_input_guards_and_profile_specific_approval_keys(self):
        for profile, template in TEMPLATES.items():
            for keys in (None, "default", "strict"):
                with self.subTest(profile=profile, keys=keys):
                    current = self.current.copy()
                    if keys:
                        current["tools"] = {"approvalKeys": keys}
                    config = render(template, current, self.home)
                    self.assertEqual(config["input"]["confirmClear"], "double")
                    self.assertEqual(config["input"]["confirmExit"], "double")
                    self.assertEqual(
                        config.get("tools", {}).get("approvalKeys"),
                        "strict" if profile == "default" else keys,
                    )

    def test_text_tool_calls_stay_configurable_only_in_experimental(self):
        for profile, template in TEMPLATES.items():
            for enabled in (True, False):
                with self.subTest(profile=profile, enabled=enabled):
                    current = {"tools": {"textToolCalls": enabled}}
                    config = render(template, current, self.home)
                    self.assertIs(
                        config["tools"]["textToolCalls"],
                        enabled if profile == "experimental" else False,
                    )

    def test_usage_migration_replaces_legacy_and_already_migrated_settings(self):
        current = {
            "display": {
                "showTokenUsage": True,
                "showTurnTime": True,
                "usage": {"enabled": False, "items": ["request.delta"]},
            }
        }
        for profile, template in TEMPLATES.items():
            with self.subTest(profile=profile):
                config = render(template, current, self.home)
                display = config["display"]
                self.assertNotIn("showTokenUsage", display)
                self.assertNotIn("showTurnTime", display)
                self.assertTrue(display["usage"]["enabled"])
                self.assertIn("request.cost", display["usage"]["items"])
                self.assertNotIn("request.delta", display["usage"]["items"])
                self.assertEqual(render(template, config, self.home), config)

    def test_default_settings_do_not_leak_into_other_profiles(self):
        settings = [
            ("session", "worktreeScope", "directory", "repo"),
            ("bash", "gitGuard", False, True),
            ("input", "confirmInterrupt", True, False),
            ("task", "maxIdleAgents", 8, 4),
            ("task", "capEffortAtParent", False, True),
            ("images", "questionRouting", "active", "auto"),
            ("display", "toolActivity", "concise", "hidden"),
        ]
        existing = {}
        for section, key, _, other in settings:
            existing.setdefault(section, {})[key] = other
        default = render(TEMPLATES["default"], existing, self.home)
        (self.home / ".omp/agent/config.yml").write_text(json.dumps(default))
        for section, key, expected, _ in settings:
            self.assertEqual(default[section][key], expected)
        for profile in ("security", "experimental"):
            for current in ({}, existing):
                with self.subTest(profile=profile, current=current):
                    config = render(TEMPLATES[profile], current, self.home)
                    for section, key, _, other in settings:
                        if current:
                            self.assertEqual(config[section][key], other)
                        else:
                            self.assertNotIn(key, config.get(section, {}))

    def test_quota_guards_preserve_model_routing_and_retry_choices(self):
        for profile, template in TEMPLATES.items():
            with self.subTest(profile=profile):
                config = render(template, self.current, self.home)
                for role, model in self.current["modelRoles"].items():
                    self.assertEqual(config["modelRoles"][role], model)
                for key in ("maxRetries", "modelFallback"):
                    self.assertEqual(config["retry"][key], self.current["retry"][key])
                self.assertEqual(
                    config["retry"]["fallbackChains"]["default"],
                    ENFORCED_DEFAULT_CHAIN.get(
                        profile, self.current["retry"]["fallbackChains"]["default"]
                    ),
                )
                self.assertEqual(config["codexResets"]["keepCredits"], 2)
                self.assertEqual(render(template, config, self.home), config)

    def test_per_call_codex_models_survive_migration_without_changing_task_role(self):
        self.current["task"] = {
            "agentModelOverrides": {"task": "@task", "scout": "@smol", "sonic": "@smol"}
        }
        config = render(TEMPLATES["default"], self.current, self.home)
        task = config["task"]
        self.assertEqual(config["modelRoles"]["task"], self.current["modelRoles"]["task"])
        self.assertTrue({"task", "scout", "sonic"}.isdisjoint(task["agentModelOverrides"]))
        grants = {value.split(":")[0] for value in config["modelRoles"].values()}
        codex = {m for m in config["enabledModels"] if m.startswith("openai-codex/")}
        self.assertLessEqual(codex, grants.intersection(task["perCallModelAllow"]))
        (self.home / ".omp/agent/config.yml").write_text(json.dumps(config))
        security = render(TEMPLATES["security"], {}, self.home)
        self.assertNotIn("task_sol", security["modelRoles"])
        self.assertEqual(security["task"]["agentModelOverrides"]["task"], "@task")
        self.assertEqual(render(TEMPLATES["default"], config, self.home), config)

        self.current["task"]["agentModelOverrides"]["task"] = "@slow"
        custom = render(TEMPLATES["default"], self.current, self.home)
        self.assertEqual(custom["task"]["agentModelOverrides"]["task"], "@slow")

    def test_default_profile_moves_replaced_codex_roles_to_successors(self):
        self.current["modelRoles"] = {
            "slow": "openai-codex/gpt-6-astra:xhigh",
            "review": "openai-codex/gpt-6.1-sol",
            "advisor": "openai-codex/gpt-6-luna:high",
            "task": "anthropic/claude-haiku-5-5:low",
        }
        config = render(TEMPLATES["default"], self.current, self.home)
        self.assertEqual(config["modelRoles"]["slow"], "openai-codex/gpt-6.3-astra:xhigh")
        self.assertEqual(config["modelRoles"]["review"], "openai-codex/gpt-6.2-sol")
        self.assertEqual(config["modelRoles"]["advisor"], "openai-codex/gpt-6-luna:high")
        self.assertEqual(config["modelRoles"]["task"], "anthropic/claude-haiku-5-5:low")
        self.assertEqual(render(TEMPLATES["default"], config, self.home), config)

    def test_legacy_tui_scrollback_removed_and_secrets_normalized(self):
        legacy = {
            "tui": {"imeSafeCursor": True, "completeScrollback": True},
            "secrets": {"enabled": True},
        }
        (self.home / ".omp/agent/config.yml").write_text(json.dumps(legacy))
        for profile, template in TEMPLATES.items():
            for current in ({}, legacy, {"secrets": {"enabled": False}}):
                with self.subTest(profile=profile, current=current):
                    config = render(template, current, self.home)
                    self.assertNotIn("completeScrollback", config["tui"])
                    self.assertTrue(config["tui"]["imeSafeCursor"])
                    self.assertEqual(config["secrets"]["enabled"], "on")
                    self.assertEqual(render(template, config, self.home), config)

    def test_default_subagent_mcp_and_cache_retention_do_not_leak(self):
        expected_mcp = {
            "scout": "none",
            "sonic": "none",
            "reviewer": "none",
            "security-reviewer": "none",
        }
        expected_cache = {
            "reviewer": "short",
            "security-reviewer": "short",
            "scout": "short",
            "sonic": "short",
        }
        existing_default = {
            "task": {
                "agentMcp": {"reviewer": ["github"], "custom": ["github"]},
                "agentCacheRetentionOverrides": {"reviewer": "long", "task": "long"},
            }
        }
        default = render(TEMPLATES["default"], existing_default, self.home)
        self.assertEqual(
            default["task"]["agentMcp"],
            {**expected_mcp, "custom": ["github"]},
        )
        self.assertEqual(
            default["task"]["agentCacheRetentionOverrides"],
            {**expected_cache, "task": "long"},
        )
        self.assertEqual(render(TEMPLATES["default"], default, self.home), default)

        (self.home / ".omp/agent/config.yml").write_text(json.dumps(default))
        other_existing = {
            "task": {
                "agentMcp": {"reviewer": ["github"]},
                "agentCacheRetentionOverrides": {"reviewer": "long"},
            }
        }
        for profile in ("security", "experimental"):
            for current in ({}, other_existing):
                with self.subTest(profile=profile, current=current):
                    config = render(TEMPLATES[profile], current, self.home)
                    if current:
                        self.assertEqual(
                            config["task"]["agentMcp"],
                            other_existing["task"]["agentMcp"],
                        )
                        self.assertEqual(
                            config["task"]["agentCacheRetentionOverrides"],
                            other_existing["task"]["agentCacheRetentionOverrides"],
                        )
                    else:
                        self.assertNotIn("agentMcp", config["task"])
                        self.assertNotIn(
                            "agentCacheRetentionOverrides", config["task"]
                        )

    def test_default_enables_all_stencil_models_without_leaking(self):
        default = render(TEMPLATES["default"], {}, self.home)
        self.assertIn("stencil/**", default["enabledModels"])
        self.assertEqual(render(TEMPLATES["default"], default, self.home), default)
        (self.home / ".omp/agent/config.yml").write_text(json.dumps(default))
        for profile in ("security", "experimental"):
            with self.subTest(profile=profile):
                config = render(TEMPLATES[profile], {}, self.home)
                self.assertNotIn("stencil/**", config["enabledModels"])

    def test_setup_version_defaults_to_three_and_preserves_higher(self):
        for profile, template in TEMPLATES.items():
            with self.subTest(profile=profile):
                fresh = render(template, {}, self.home)
                self.assertEqual(fresh["setupVersion"], 3)
                preserved = render(template, {"setupVersion": 4}, self.home)
                self.assertEqual(preserved["setupVersion"], 4)

    def test_security_migrates_replaced_codex_models_in_existing_config(self):
        current = {
            "enabledModels": [
                "openai-codex/gpt-6.1-sol",
                "openai-codex/gpt-daybreak-blue-latest",
                "anthropic/claude-opus-5-5",
            ],
            "modelRoles": {
                "review": "openai-codex/gpt-6.1-sol:high",
                "security_openai": "openai-codex/gpt-daybreak-blue-latest:medium",
            },
            "task": {
                "perCallModelAllow": [
                    "openai-codex/gpt-6.1-sol",
                    "openai-codex/gpt-daybreak-blue-latest",
                    "openai-codex/gpt-6-luna",
                ]
            },
        }
        config = render(TEMPLATES["security"], current, self.home)
        self.assertEqual(config["modelRoles"]["review"], "openai-codex/gpt-6.2-sol:high")
        self.assertEqual(
            config["modelRoles"]["security_openai"], "openai-codex/gpt-6.3-astra:medium"
        )
        self.assertNotIn("openai-codex/gpt-6.1-sol", config["enabledModels"])
        self.assertNotIn("openai-codex/gpt-daybreak-blue-latest", config["enabledModels"])
        self.assertIn("anthropic/claude-opus-5-5", config["enabledModels"])
        self.assertEqual(
            config["task"]["perCallModelAllow"],
            [
                "openai-codex/gpt-6.2-sol",
                "openai-codex/gpt-6.3-astra",
                "openai-codex/gpt-6-luna",
            ],
        )
        self.assertEqual(render(TEMPLATES["security"], config, self.home), config)


if __name__ == "__main__":
    unittest.main()
