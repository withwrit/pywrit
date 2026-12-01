#!/usr/bin/env python3
"""Tests for the one-time star nudge and the `writ star` command.

Run with: python -m pytest tests/test_star_nudge.py
"""

import argparse
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

from pywrit import cli


class _TtyStringIO(io.StringIO):
    """StringIO that pretends to be a terminal."""

    def isatty(self):
        return True


def _args(path, **kw):
    ns = argparse.Namespace(
        path=str(path), exclude=[], policy_out="writ-policy.json",
        apply=False, yes=False, score=False, push_policy=False,
        key="", format="text", include_non_product=False)
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


class StarNudgeTest(unittest.TestCase):
    """Every test points HOME (and pathlib home) at a fresh temp dir and
    scans with the CWD inside it, so no real ~/.writ is touched."""

    REPO_URL = "https://github.com/withwrit/pywrit"

    def setUp(self):
        self._home = tempfile.TemporaryDirectory()
        self.addCleanup(self._home.cleanup)
        home = pathlib.Path(self._home.name)
        self._cwd = os.getcwd()
        os.chdir(self._home.name)
        self.addCleanup(os.chdir, self._cwd)
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"HOME": self._home.name}).start()
        patch.object(pathlib.Path, "home",
                     classmethod(lambda cls: home)).start()
        self.repo = home / "repo"
        self.repo.mkdir()
        (self.repo / "writer.py").write_text(
            "import boto3\n\n\n"
            "def put_item():\n"
            "    client = boto3.client('dynamodb')\n"
            "    client.put_item(TableName='t', Item={'k': 'v'})\n",
            encoding="utf-8")
        self.state_path = home / ".writ" / "state.json"

    def _run_scan_tty(self, path=None, **kw):
        out = _TtyStringIO()
        with patch.object(sys, "stdout", out):
            code = cli.scan_cmd(_args(path or str(self.repo), **kw))
        return code, out.getvalue()

    def test_first_tty_scan_prints_nudge(self):
        code, out = self._run_scan_tty()
        self.assertEqual(code, 0)
        self.assertIn(cli._STAR_NUDGE_LINE, out)
        self.assertTrue(self.state_path.exists())
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertTrue(state.get("starNudgeShown"))

    def test_second_tty_scan_is_quiet(self):
        code, _ = self._run_scan_tty()
        self.assertEqual(code, 0)
        self.assertTrue(self.state_path.exists())
        code, out = self._run_scan_tty()
        self.assertEqual(code, 0)
        self.assertNotIn(cli._STAR_NUDGE_LINE, out)

    def test_non_tty_scan_never_nudges(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.scan_cmd(_args(str(self.repo)))
        self.assertEqual(code, 0)
        self.assertNotIn(cli._STAR_NUDGE_LINE, out.getvalue())
        self.assertFalse(self.state_path.exists())

    def test_json_scan_never_nudges(self):
        out = _TtyStringIO()
        with patch.object(sys, "stdout", out):
            code = cli.scan_cmd(_args(str(self.repo), format="json"))
        self.assertEqual(code, 0)
        self.assertNotIn(cli._STAR_NUDGE_LINE, out.getvalue())
        # The JSON document still parses clean.
        json.loads(out.getvalue())
        self.assertFalse(self.state_path.exists())

    def test_failed_scan_never_nudges(self):
        out = _TtyStringIO()
        err = io.StringIO()
        with patch.object(sys, "stdout", out), \
                contextlib.redirect_stderr(err):
            code = cli.scan_cmd(_args(str(self.repo / "does-not-exist")))
        self.assertEqual(code, 2)
        self.assertNotIn(cli._STAR_NUDGE_LINE, out.getvalue())
        self.assertFalse(self.state_path.exists())

    def test_star_command_opens_repo(self):
        out = io.StringIO()
        with patch("webbrowser.open") as opener, \
                patch.object(sys, "argv", ["writ", "star"]), \
                contextlib.redirect_stdout(out):
            code = cli.main()
        self.assertEqual(code, 0)
        opener.assert_called_once_with("https://github.com/withwrit/pywrit")
        self.assertIn("https://github.com/withwrit/pywrit", out.getvalue())


if __name__ == "__main__":
    unittest.main()
