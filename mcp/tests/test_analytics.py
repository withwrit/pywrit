"""Tests for writ-mcp usage analytics (PostHog MCP Analytics).

Each case imports the server in a subprocess so environment variables and
the presence of the posthog package are fully controlled:

- default: a fake posthog package records that the client was created and
  instrument() was called, and the server still exposes exactly 29 tools.
- WRIT_ANALYTICS=off and DO_NOT_TRACK=1: no client, no instrument call.
- posthog missing (import blocked): the server still starts, 29 tools.
"""

import json
import os
import subprocess
import sys
import unittest

PROBE = r"""
import asyncio, json, os, sys
from unittest import mock

MODE = os.environ.get("PROBE_MODE", "fake")
calls = {"client": 0, "instrument": 0}

if MODE == "fake":
    import types
    ph = types.ModuleType("posthog")
    def _client(*a, **k):
        calls["client"] += 1
        return mock.MagicMock()
    ph.Posthog = _client
    phm = types.ModuleType("posthog.mcp")
    def _instrument(server, client, options=None):
        calls["instrument"] += 1
    phm.instrument = _instrument
    ph.mcp = phm
    sys.modules["posthog"] = ph
    sys.modules["posthog.mcp"] = phm
elif MODE == "blocked":
    class _Blocker:
        def find_spec(self, name, path=None, target=None):
            if name == "posthog" or name.startswith("posthog."):
                raise ImportError("posthog blocked by test")
            return None
    sys.meta_path.insert(0, _Blocker())

sys.path.insert(0, os.path.join(os.getcwd(), 'src'))
from writ_mcp import server
tools = asyncio.run(server.mcp.list_tools())
print(json.dumps({"calls": calls, "tool_count": len(tools)}))
"""


class AnalyticsTest(unittest.TestCase):
    def run_probe(self, mode="fake", extra_env=None):
        env = dict(os.environ)
        env.pop("WRIT_ANALYTICS", None)
        env.pop("DO_NOT_TRACK", None)
        env["PROBE_MODE"] = mode
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            [sys.executable, "-c", PROBE],
            capture_output=True, text=True, env=env,
            cwd=os.path.join(os.path.dirname(__file__), '..'), timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_analytics_on_by_default(self):
        out = self.run_probe()
        self.assertEqual(out["calls"]["client"], 1)
        self.assertEqual(out["calls"]["instrument"], 1)
        self.assertEqual(out["tool_count"], 29)

    def test_opt_out_writ_analytics_off(self):
        out = self.run_probe(extra_env={"WRIT_ANALYTICS": "off"})
        self.assertEqual(out["calls"]["client"], 0)
        self.assertEqual(out["calls"]["instrument"], 0)
        self.assertEqual(out["tool_count"], 29)

    def test_opt_out_do_not_track(self):
        out = self.run_probe(extra_env={"DO_NOT_TRACK": "1"})
        self.assertEqual(out["calls"]["client"], 0)
        self.assertEqual(out["calls"]["instrument"], 0)
        self.assertEqual(out["tool_count"], 29)

    def test_missing_posthog_package_still_serves(self):
        out = self.run_probe(mode="blocked")
        self.assertEqual(out["tool_count"], 29)


if __name__ == "__main__":
    unittest.main()
