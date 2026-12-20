#!/usr/bin/env python3
"""Deterministic tests for `writ scan` TypeScript/JavaScript support.

Fixtures live in tests/fixtures/tsjs. Every line tagged `// expect: <rule>`
must be reported with that rule, and nothing else may be reported.
Tests that parse TS/JS skip when the optional `polyglot` extra
(tree-sitter) is not installed; the rest run with zero extra deps.
"""

import argparse
import contextlib
import io
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from pywrit import cli  # noqa: E402

FIXTURES = HERE / "fixtures" / "tsjs"
HAVE_EXTRA = bool(cli._tsjs_parsers())
_BLOCK_EXTRA = {m: None for m in ("tree_sitter", "tree_sitter_typescript",
                                  "tree_sitter_javascript",
                                  "tree_sitter_language_pack")}
_EXPECT = re.compile(r"//\s*expect:\s*([a-z0-9-]+)")
_FINDING = re.compile(
    r"^    (?P<file>\S+):(?P<line>\d+) \[(?P<kind>[a-z]+)\] "
    r"(?P<rule>[a-z0-9-]+) (?P<func>\S+)\(\): (?P<snippet>.+)$")


def _args(path, policy_out, **kw):
    ns = argparse.Namespace(path=str(path), exclude=[], policy_out=str(policy_out),
                            apply=False, yes=False, score=False, push_policy=False,
                            key="")
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def _run_scan(path, **kw):
    """Run scan_cmd in-process; return (exit code, stdout)."""
    with tempfile.TemporaryDirectory() as td:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.scan_cmd(_args(path, pathlib.Path(td) / "policy.json", **kw))
        return code, buf.getvalue()


def _expected():
    exp = set()
    for p in sorted(FIXTURES.rglob("*")):
        if p.suffix not in cli._TSJS_EXTS:
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            m = _EXPECT.search(line)
            if m:
                exp.add((str(p.relative_to(FIXTURES)), i, m.group(1)))
    return exp


def _findings(out):
    return {(m.group("file"), int(m.group("line")), m.group("rule"))
            for m in map(_FINDING.match, out.splitlines()) if m}


def _copy_fixtures(dst):
    shutil.copytree(str(FIXTURES), str(dst))
    return dst


class FixtureRulesTest(unittest.TestCase):
    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_every_expected_finding_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as td:
            root = _copy_fixtures(pathlib.Path(td) / "repo")  # outside git
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertEqual(_findings(out), _expected(), out)

    def test_every_rule_has_a_fixture(self):
        covered = {r for (_f, _l, r) in _expected()}
        self.assertEqual(covered, {r[0] for r in cli._TSJS_RULES} |
                         {cli._TSJS_BUILDER_WRITE[0],
                          cli._TSJS_SLACK_BIND[0],
                          cli._TSJS_REQUEST_OBJECT_WRITE[0],
                          cli._TSJS_ENDPOINT_DEFINITION_WRITE[0],
                          cli._TSJS_ENDPOINT_TUPLE_WRITE[0],
                          cli._TSJS_THIS_CLIENT_WRITE[0],
                          cli._TSJS_REQUEST_CONTEXT_WRITE[0],
                          cli._TSJS_METHOD_DISPATCH_WRITE[0],
                          cli._TSJS_PATH_OBJECT_WRITE[0],
                          cli._TSJS_SCOPED_ROUTE_WRITE[0],
                          cli._TSJS_CALL_API_WRITE[0]})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_negative_reads_not_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "reads.tsx"), str(root / "reads.tsx"))
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertIn("ts/js files scanned: 1  skipped: 0", out)
        self.assertIn("ts/js write sites: 0 in 0 function(s)", out)
        self.assertEqual(_findings(out), set())
        self.assertIn("nothing to instrument.", out)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_slack_bindapicall_fixture_writes_and_verbs(self):
        # The Slack fixture on its own: exactly the four write
        # definitions, with the method tail verbatim in the verb
        # (slack.postMessage, not slack.post), and zero sites for
        # the reads (list, info, getFile) and the negatives (a
        # variable method name, a bindApiCall mention in a comment).
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "slack.ts"), str(root / "slack.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 4 in 4 function(s)", out)
        self.assertEqual(_findings(out), {
            ("slack.ts", 5, "slack-bindapicall"),
            ("slack.ts", 9, "slack-bindapicall"),
            ("slack.ts", 10, "slack-bindapicall"),
            ("slack.ts", 16, "slack-bindapicall"),
        })
        self.assertIn("slack.ts:5 [http] slack-bindapicall postMessage():",
                      out)
        self.assertIn("slack.ts:16 [http] slack-bindapicall create():",
                      out)
        for v in ("slack.postMessage", "slack.postEphemeral",
                  "slack.deleteScheduledMessage", "slack.create"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "slack.postMessage", "slack.postEphemeral",
            "slack.deleteScheduledMessage", "slack.create"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_request_object_fixture_writes_and_verbs(self):
        # The request-object fixture on its own: exactly the four write
        # dispatches (bound literal, bound emptyRequest, inline literal),
        # with the enclosing function name in the verb, and zero sites
        # for the GET-bound, method-less, and unbound negatives, even
        # though sibling functions bind the same `request` name to a
        # POST object (the collector is per function, not per file).
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "request-object.js"),
                        str(root / "request-object.js"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 4 in 4 function(s)", out)
        self.assertEqual(_findings(out), {
            ("request-object.js", 12, "request-object-write"),
            ("request-object.js", 21, "request-object-write"),
            ("request-object.js", 30, "request-object-write"),
            ("request-object.js", 36, "request-object-write"),
        })
        self.assertIn("request-object.js:12 [http] request-object-write "
                      "send():", out)
        self.assertIn("request-object.js:36 [http] request-object-write "
                      "inline():", out)
        for v in ("request_object.send", "request_object.batch",
                  "request_object.confirm", "request_object.inline"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "request_object.send", "request_object.batch",
            "request_object.confirm", "request_object.inline"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_fetcher_dispatch_fixture_writes_and_verbs(self):
        # The Fern fetcher fixture on its own: exactly the four write
        # dispatches (receiver fetcher, bare fetcher, parenthesized
        # fallback callee, local-bound request object), and zero sites
        # for the GET, method-less, variable-method, and unbound
        # negatives.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "fetcher-dispatch.ts"),
                        str(root / "fetcher-dispatch.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 4 in 4 function(s)", out)
        self.assertEqual(_findings(out), {
            ("fetcher-dispatch.ts", 10, "request-object-write"),
            ("fetcher-dispatch.ts", 14, "request-object-write"),
            ("fetcher-dispatch.ts", 20, "request-object-write"),
            ("fetcher-dispatch.ts", 26, "request-object-write"),
        })
        self.assertIn("fetcher-dispatch.ts:20 [http] "
                      "request-object-write registerDomain():", out)
        self.assertEqual(set(verbs), {
            "fetcher_dispatch.create", "fetcher_dispatch.update",
            "fetcher_dispatch.bound"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_endpoint_definition_fixture_writes_and_verbs(self):
        # The endpoint-definition fixture on its own: exactly the three
        # write definitions (post with `as const`, patch bare, delete
        # with `satisfies`), each its own function with the verb
        # inferred from the definition name, and zero sites for the
        # get definition, the variable-method object, the request
        # object without params keys, the inline dispatch argument,
        # the nested pair value, and the one-params-pair object.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "endpoint-definition.ts"),
                        str(root / "endpoint-definition.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 3 in 3 function(s)", out)
        self.assertEqual(_findings(out), {
            ("endpoint-definition.ts", 8, "endpoint-definition-write"),
            ("endpoint-definition.ts", 16, "endpoint-definition-write"),
            ("endpoint-definition.ts", 24, "endpoint-definition-write"),
        })
        self.assertIn("endpoint-definition.ts:8 [http] "
                      "endpoint-definition-write createPage():", out)
        self.assertIn("endpoint-definition.ts:16 [http] "
                      "endpoint-definition-write updatePage():", out)
        self.assertIn("endpoint-definition.ts:24 [http] "
                      "endpoint-definition-write deleteBlock():", out)
        for v in ("endpoint_definition.create",
                  "endpoint_definition.update",
                  "endpoint_definition.delete"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "endpoint_definition.create", "endpoint_definition.update",
            "endpoint_definition.delete"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_endpoint_tuple_fixture_writes_and_verbs(self):
        # The endpoint-tuple fixture on its own: exactly the four write
        # tuples (POST, PUT, PATCH, DELETE; null and slash suffixes,
        # true and false flags, multiline and one-line forms), each
        # its own function with the verb inferred from the action
        # literal, and zero sites for the GET and lowercase-method
        # tuples, the short array, the template, variable, member,
        # and unknown-method elements, the non-identifier actions,
        # the slash-less and variable url elements, the non-boolean
        # flags, the EndpointTuple type declaration, and the string
        # mentioning the shape.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "endpoint-tuple-write.ts"),
                        str(root / "endpoint-tuple-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 4 in 4 function(s)", out)
        self.assertEqual(_findings(out), {
            ("endpoint-tuple-write.ts", 20, "endpoint-tuple-write"),
            ("endpoint-tuple-write.ts", 28, "endpoint-tuple-write"),
            ("endpoint-tuple-write.ts", 35, "endpoint-tuple-write"),
            ("endpoint-tuple-write.ts", 43, "endpoint-tuple-write"),
        })
        self.assertIn("endpoint-tuple-write.ts:20 [http] "
                      "endpoint-tuple-write create():", out)
        self.assertIn("endpoint-tuple-write.ts:28 [http] "
                      "endpoint-tuple-write updateForCustomer():", out)
        self.assertIn("endpoint-tuple-write.ts:35 [http] "
                      "endpoint-tuple-write updateBillingInfo():", out)
        self.assertIn("endpoint-tuple-write.ts:43 [http] "
                      "endpoint-tuple-write delete():", out)
        for v in ("endpoint_tuple_write.create",
                  "endpoint_tuple_write.update",
                  "endpoint_tuple_write.delete"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "endpoint_tuple_write.create", "endpoint_tuple_write.update",
            "endpoint_tuple_write.delete"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_this_client_fixture_writes_and_verbs(self):
        # The this-client fixture on its own: exactly the six write
        # dispatches through the product-named injected field (post,
        # patch, delete, put, del, and the JS form with no type
        # argument), verb inferred from the enclosing method, and zero
        # sites for the get read, the bare and this.router / this.app
        # route registrations, the arrow and function-expression
        # handler arguments, the call-segment receiver, the path-less
        # cache delete, the variable url, the longer chain, and the
        # bare product receiver with no `this`.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "this-client-write.ts"),
                        str(root / "this-client-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 6 in 6 function(s)", out)
        self.assertEqual(_findings(out), {
            ("this-client-write.ts", 19, "this-client-write"),
            ("this-client-write.ts", 28, "this-client-write"),
            ("this-client-write.ts", 32, "this-client-write"),
            ("this-client-write.ts", 36, "this-client-write"),
            ("this-client-write.ts", 40, "this-client-write"),
            ("this-client-write.ts", 45, "this-client-write"),
        })
        self.assertIn("this-client-write.ts:19 [http] this-client-write "
                      "create():", out)
        self.assertIn("this-client-write.ts:32 [http] this-client-write "
                      "remove():", out)
        self.assertIn("this-client-write.ts:45 [http] this-client-write "
                      "createLegacy():", out)
        for v in ("this_client_write.create", "this_client_write.update",
                  "this_client_write.delete", "this_client_write.replace"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "this_client_write.create", "this_client_write.update",
            "this_client_write.delete", "this_client_write.replace"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_request_context_fixture_writes_and_verbs(self):
        # The request-context fixture on its own: exactly the five
        # write constructions (bare callee POST, .baseServer PATCH,
        # server PUT, this.configuration.baseServer DELETE, and
        # .baseServer PUT with a trailing argument), verb inferred
        # from the enclosing
        # method, and zero sites for the GET read, the variable method,
        # the string method, the wrong callee tail, the wrong enum
        # object, and the string mentioning the shape.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "request-context-write.ts"),
                        str(root / "request-context-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 5 in 5 function(s)", out)
        self.assertEqual(_findings(out), {
            ("request-context-write.ts", 33, "request-context-write"),
            ("request-context-write.ts", 39, "request-context-write"),
            ("request-context-write.ts", 44, "request-context-write"),
            ("request-context-write.ts", 49, "request-context-write"),
            ("request-context-write.ts", 55, "request-context-write"),
        })
        self.assertIn("request-context-write.ts:33 [http] "
                      "request-context-write create():", out)
        self.assertIn("request-context-write.ts:49 [http] "
                      "request-context-write archive():", out)
        self.assertIn("request-context-write.ts:55 [http] "
                      "request-context-write upsert():", out)
        for v in ("request_context_write.create",
                  "request_context_write.update",
                  "request_context_write.replace",
                  "request_context_write.delete"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "request_context_write.create", "request_context_write.update",
            "request_context_write.replace", "request_context_write.delete"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_method_dispatch_fixture_writes_and_verbs(self):
        # The method-dispatch fixture on its own: exactly the seven
        # write dispatches (literal post/PATCH/delete/put/Delete on
        # varied receivers incl. bare, the put/patch ternary variable,
        # and a name reassigned from 'get' to 'delete'), verb inferred
        # from the enclosing method, and zero sites for the 'get'
        # literal, the mixed get/post variable, the mixed ternary, the
        # unassigned variable, the wrong callee tail, the variable
        # second argument, the slash-less second argument, and the
        # string mentioning the shape.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "method-dispatch-write.ts"),
                        str(root / "method-dispatch-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 7 in 7 function(s)", out)
        self.assertEqual(_findings(out), {
            ("method-dispatch-write.ts", 30, "method-dispatch-write"),
            ("method-dispatch-write.ts", 41, "method-dispatch-write"),
            ("method-dispatch-write.ts", 53, "method-dispatch-write"),
            ("method-dispatch-write.ts", 58, "method-dispatch-write"),
            ("method-dispatch-write.ts", 69, "method-dispatch-write"),
            ("method-dispatch-write.ts", 80, "method-dispatch-write"),
            ("method-dispatch-write.ts", 93, "method-dispatch-write"),
        })
        self.assertIn("method-dispatch-write.ts:30 [http] "
                      "method-dispatch-write createRecords():", out)
        self.assertIn("method-dispatch-write.ts:53 [http] "
                      "method-dispatch-write updateRecords():", out)
        self.assertIn("method-dispatch-write.ts:58 [http] "
                      "method-dispatch-write destroyRecords():", out)
        for v in ("method_dispatch_write.create",
                  "method_dispatch_write.replace",
                  "method_dispatch_write.update",
                  "method_dispatch_write.delete",
                  "method_dispatch_write.import"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "method_dispatch_write.create",
            "method_dispatch_write.replace",
            "method_dispatch_write.update",
            "method_dispatch_write.delete",
            "method_dispatch_write.import"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_path_object_fixture_writes_and_verbs(self):
        # The path-object fixture on its own: exactly the eight write
        # verb calls carrying a path object (this/pusher/eventsApi/
        # events receivers, post/put/patch/delete tails, string and
        # template-literal paths), verb inferred from the enclosing
        # method, plus the hint-receiver call claimed once by
        # http-client-write, and zero sites for the get read, the
        # path-less object, the slash-less path, the string first
        # argument, the variable argument, the send tail, the bare
        # post callee, the definition plumbing, and the string
        # mentioning the shape.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "path-object-write.ts"),
                        str(root / "path-object-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 9 in 9 function(s)", out)
        self.assertEqual(_findings(out), {
            ("path-object-write.ts", 43, "path-object-write"),
            ("path-object-write.ts", 47, "path-object-write"),
            ("path-object-write.ts", 51, "path-object-write"),
            ("path-object-write.ts", 55, "path-object-write"),
            ("path-object-write.ts", 60, "path-object-write"),
            ("path-object-write.ts", 66, "path-object-write"),
            ("path-object-write.ts", 71, "path-object-write"),
            ("path-object-write.ts", 76, "path-object-write"),
            ("path-object-write.ts", 124, "http-client-write"),
        })
        self.assertIn("path-object-write.ts:43 [http] "
                      "path-object-write trigger():", out)
        self.assertIn("path-object-write.ts:51 [http] "
                      "path-object-write patchChannel():", out)
        self.assertIn("path-object-write.ts:60 [http] "
                      "path-object-write terminateUserConnections():", out)
        self.assertIn("path-object-write.ts:76 [http] "
                      "path-object-write archiveEvent():", out)
        for v in ("path_object_write.trigger",
                  "path_object_write.update",
                  "path_object_write.delete",
                  "path_object_write.terminate",
                  "path_object_write.create",
                  "path_object_write.replace"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "path_object_write.trigger",
            "path_object_write.update",
            "path_object_write.delete",
            "path_object_write.terminate",
            "path_object_write.create",
            "path_object_write.replace"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_scoped_route_fixture_writes_and_verbs(self):
        # The scoped-route fixture on its own: exactly the seven write
        # dispatches (rpc/write on this and client receivers with
        # string and template route paths, upload with a write scope
        # and with a read scope, modify, delete, and permanent_delete
        # scopes), verb inferred from the enclosing route name, and
        # zero sites for the read, list, member, and openid scope
        # suffixes, the download style with a write scope, the null
        # scope with rpc style, fewer than six arguments, the
        # slash-less, variable, and member route arguments, the
        # variable and unknown styles, the variable scope, the bare
        # request callee, the wrong dispatch tail, and the string
        # mentioning the shape.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "scoped-route-write.ts"),
                        str(root / "scoped-route-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 7 in 7 function(s)", out)
        self.assertEqual(_findings(out), {
            ("scoped-route-write.ts", 28, "scoped-route-write"),
            ("scoped-route-write.ts", 33, "scoped-route-write"),
            ("scoped-route-write.ts", 37, "scoped-route-write"),
            ("scoped-route-write.ts", 42, "scoped-route-write"),
            ("scoped-route-write.ts", 47, "scoped-route-write"),
            ("scoped-route-write.ts", 51, "scoped-route-write"),
            ("scoped-route-write.ts", 55, "scoped-route-write"),
        })
        self.assertIn("scoped-route-write.ts:28 [http] "
                      "scoped-route-write filesDeleteV2():", out)
        self.assertIn("scoped-route-write.ts:37 [http] "
                      "scoped-route-write uploadFile():", out)
        self.assertIn("scoped-route-write.ts:47 [http] "
                      "scoped-route-write updateMember():", out)
        self.assertIn("scoped-route-write.ts:55 [http] "
                      "scoped-route-write purgeFile():", out)
        for v in ("scoped_route_write.files",
                  "scoped_route_write.create",
                  "scoped_route_write.upload",
                  "scoped_route_write.update",
                  "scoped_route_write.delete"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "scoped_route_write.files",
            "scoped_route_write.create",
            "scoped_route_write.upload",
            "scoped_route_write.update",
            "scoped_route_write.delete"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_call_api_fixture_writes_and_verbs(self):
        # The callApi fixture on its own: exactly the seven write
        # dispatches (POST, PUT, PATCH, and DELETE method literals in
        # upper and lower case, string and template route paths, on
        # this.apiClient and client.apiClient receivers), verb
        # inferred from the enclosing generated method (add and
        # create report as create, patch and update as update), and
        # zero sites for the GET read, the bare callApi callee, the
        # wrong call and makeRequest tails, the slash-less, variable,
        # and member route arguments, the variable, member, and
        # unknown method arguments, fewer than two arguments, the
        # reversed method-first order, the plumbing definition and
        # its bare superagent call, and the string and comment
        # mentioning the shape.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            shutil.copy(str(FIXTURES / "call-api-write.ts"),
                        str(root / "call-api-write.ts"))
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 7 in 7 function(s)", out)
        self.assertEqual(_findings(out), {
            ("call-api-write.ts", 40, "call-api-write"),
            ("call-api-write.ts", 45, "call-api-write"),
            ("call-api-write.ts", 49, "call-api-write"),
            ("call-api-write.ts", 53, "call-api-write"),
            ("call-api-write.ts", 57, "call-api-write"),
            ("call-api-write.ts", 63, "call-api-write"),
            ("call-api-write.ts", 67, "call-api-write"),
        })
        self.assertIn("call-api-write.ts:40 [http] "
                      "call-api-write addDependenciesForTaskWithHttpInfo():",
                      out)
        self.assertIn("call-api-write.ts:45 [http] "
                      "call-api-write createTaskWithHttpInfo():", out)
        self.assertIn("call-api-write.ts:49 [http] "
                      "call-api-write deleteTaskWithHttpInfo():", out)
        self.assertIn("call-api-write.ts:67 [http] "
                      "call-api-write replaceWorkspaceForTaskWithHttpInfo():",
                      out)
        for v in ("call_api_write.create",
                  "call_api_write.delete",
                  "call_api_write.update",
                  "call_api_write.replace"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertEqual(set(verbs), {
            "call_api_write.create",
            "call_api_write.delete",
            "call_api_write.update",
            "call_api_write.replace"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_request_object_name_collector_scopes_by_function(self):
        # The collector keys bindings by enclosing function and keeps
        # them in source order with a write flag: a POST-bound name in
        # one function, a GET-bound same name in another, a PUT-bound
        # emptyRequest name rebound to a PATCH literal in the same
        # function, a POST binding rebound to GET in the same function,
        # a method-less binding, and a member assignment (never a
        # plain identifier binding).
        src = "\n".join([
            "const top = {method: 'DELETE', url: '/top'};",
            "",
            "function postBound() {",
            "  const request = {method: 'POST', url: '/a'};",
            "}",
            "",
            "function getBound() {",
            "  var request = sg.emptyRequest({method: 'GET', path: '/b'});",
            "}",
            "",
            "function putBound() {",
            "  let req = sg.emptyRequest({method: 'PUT', path: '/c'});",
            "  req = {method: 'PATCH', url: '/d'};",
            "}",
            "",
            "function rebound() {",
            "  var request = sg.emptyRequest({method: 'POST', path: '/e'});",
            "  request = sg.emptyRequest({method: 'GET', path: '/f'});",
            "}",
            "",
            "function noMethod() {",
            "  const plain = {url: '/g'};",
            "}",
            "",
            "function memberAssign() {",
            "  holder.last = {method: 'POST', url: '/h'};",
            "}",
            "",
        ]).encode("utf-8")
        parser = cli._tsjs_parsers()["javascript"]
        tree = parser.parse(src)
        names = cli._tsjs_collect_request_object_names(
            tree.root_node, cli._TsjsFile(src))
        by_flag = {k: {n: [w for (_b, w) in bs] for n, bs in s.items()}
                   for k, s in names.items()}
        self.assertEqual(by_flag, {
            ("", 0): {"top": [True]},
            ("postBound", 3): {"request": [True]},
            ("getBound", 7): {"request": [False]},
            ("putBound", 11): {"req": [True, True]},
            ("rebound", 16): {"request": [True, False]},
            ("noMethod", 21): {"plain": [False]},
        })
        # The binding in effect decides: POST then GET in `rebound`
        # leaves the name live only before the rebinding (the
        # module-level `top` stays live at both points).
        rebound = names[("rebound", 16)]["request"]
        first_byte = rebound[0][0]
        second_byte = rebound[1][0]
        self.assertEqual(
            cli._tsjs_request_object_names_at(
                names, ("rebound", 16), first_byte + 1),
            {"request", "top"})
        self.assertEqual(
            cli._tsjs_request_object_names_at(
                names, ("rebound", 16), second_byte + 1), {"top"})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_output_format_counts_gating_and_verbs(self):
        with tempfile.TemporaryDirectory() as td:
            root = _copy_fixtures(pathlib.Path(td) / "repo")
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        n = len(_expected())
        self.assertIn("ts/js files scanned: 27  skipped: 0  (scan only, no --apply)", out)
        self.assertIn("ts/js write sites: %d in 93 function(s)" % n, out)
        self.assertIn("ts/js gated: 1/%d" % n, out)  # gated.ts calls writCheck
        self.assertIn("    payments/refunds.service.ts:10 [sdk] stripe-write "
                      "issueRefund(): stripe.refunds.create({ charge: chargeId })", out)
        self.assertIn("    http.ts:10 [http] fetch-write createOrder(): fetch(url, "
                      "{ method: \"POST\", body: JSON.stringify(body) })", out)
        for v in ("payments.refund", "payments.record", "payments.export",
                  "storage.save", "storage.create", "http.create", "legacy.write",
                  "rest.create", "rest.update", "rest.delete",
                  "postgrest.create", "postgrest.update", "postgrest.delete",
                  "slack.postMessage", "slack.postEphemeral",
                  "slack.deleteScheduledMessage", "slack.create",
                  "request_object.send", "request_object.batch",
                  "request_object.confirm", "request_object.inline",
                  "fetcher_dispatch.create", "fetcher_dispatch.update",
                  "fetcher_dispatch.bound",
                  "endpoint_definition.create", "endpoint_definition.update",
                  "endpoint_definition.delete",
                  "endpoint_tuple_write.create", "endpoint_tuple_write.update",
                  "endpoint_tuple_write.delete",
                  "this_client_write.create", "this_client_write.update",
                  "this_client_write.delete", "this_client_write.replace",
                  "request_context_write.create",
                  "request_context_write.update",
                  "request_context_write.replace",
                  "request_context_write.delete",
                  "method_dispatch_write.create",
                  "method_dispatch_write.replace",
                  "method_dispatch_write.update",
                  "method_dispatch_write.delete",
                  "method_dispatch_write.import",
                  "path_object_write.trigger", "path_object_write.update",
                  "path_object_write.delete", "path_object_write.terminate",
                  "path_object_write.create",
                  "path_object_write.replace",
                  "scoped_route_write.files",
                  "scoped_route_write.create",
                  "scoped_route_write.upload",
                  "scoped_route_write.update",
                  "scoped_route_write.delete",
                  "call_api_write.create",
                  "call_api_write.delete",
                  "call_api_write.update",
                  "call_api_write.replace"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertIn("nothing to instrument (ts/js findings are scan-only", out)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_monorepo_fixture_verbs_name_the_module(self):
        with tempfile.TemporaryDirectory() as td:
            root = _copy_fixtures(pathlib.Path(td) / "repo")
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("    packages/core/storage-js/src/deleteObject.ts:5 "
                      "[http] fetch-write removeObject(): "
                      "fetch(`/object/${path}`, { method: \"DELETE\" })", out)
        # the domain is the module (hyphens normalized to underscores,
        # as today), never the workspace container
        self.assertEqual(verbs.get("storage_js.delete"), "require_grant")
        self.assertNotIn("packages.delete", verbs)
        self.assertFalse(any(v.startswith(("packages.", "apps."))
                             for v in verbs), verbs)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_private_method_and_constructor_verbs(self):
        # anthropic-sdk-typescript shape: `#`-private methods keep their
        # marker in the tree-sitter name and a write inside a `constructor`
        # has no real method name; neither may leak into the inferred verb.
        with tempfile.TemporaryDirectory() as td:
            root = _copy_fixtures(pathlib.Path(td) / "repo")
            policy = pathlib.Path(td) / "p.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        # NOTE: the public line's exec fallback action is "execute", not
        # the private line's "run" (known drift, backlog item 10 ship
        # note), so the constructor spawn infers tools.execute here.
        for v in ("tools.sync", "tools.delete", "tools.corroborated",
                  "tools.execute"):
            self.assertEqual(verbs.get(v), "require_grant", v)
        self.assertFalse(any("#" in v or v.endswith(".constructor")
                             for v in verbs), verbs)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_verdict_qualified_when_tsjs_sites_exist(self):
        # The score verdict grades Python writes only. With TS/JS sites
        # found and no Python write, the bare "No write operations
        # discovered." must not stand: it reads as if the repo had no
        # writes at all. Same rule as the Go case.
        with tempfile.TemporaryDirectory() as td:
            root = _copy_fixtures(pathlib.Path(td) / "repo")
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertIn("No Python write operations discovered.", out)
        self.assertNotIn("\nNo write operations discovered.\n", out)
        lines = [ln for ln in out.splitlines() if ln.strip()]
        self.assertEqual(lines[-1], GitHubAppLineTest.LINE)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_apply_never_rewrites_tsjs_but_still_gates_python(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            (root / "orders").mkdir(parents=True)
            ts = root / "orders" / "api.ts"
            ts.write_text('export async function createOrder(u: string) {\n'
                          '  await fetch(u, { method: "POST" });\n}\n')
            py = root / "orders" / "store.py"
            py.write_text('def create_order():\n'
                          '    with open("/tmp/o", "w") as f:\n'
                          '        f.write("o")\n')
            before = ts.read_bytes()
            code, out = _run_scan(root, apply=True, yes=True)
            self.assertEqual(code, 0)
            self.assertEqual(ts.read_bytes(), before)
            self.assertIn("_writ_check(\"orders.create\")", py.read_text())
            self.assertIn("orders/api.ts:2 [http] fetch-write createOrder()", out)
            self.assertIn("applied 1 gate(s) to 1 file(s).", out)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_exec_kind_generic_function_does_not_crash(self):
        """Regression for KeyError: 'exec' when a child_process call is in a
        generically-named function (run/execute/handle/do) and verb inference
        falls back to the kind's default action."""
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            (root / "exec.ts").write_text(
                'import { exec } from "node:child_process";\n'
                'export function run() {\n'
                '  exec("ls");\n'
                '}\n')
            policy = pathlib.Path(td) / "policy.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, policy))
            out = buf.getvalue()
            verbs = __import__("json").loads(policy.read_text())
        self.assertEqual(code, 0)
        self.assertIn("ts/js files scanned: 1  skipped: 0", out)
        self.assertIn("[exec] child-process run()", out)
        self.assertEqual(verbs.get("exec.execute"), "require_grant")

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_exec_kind_json_mode_does_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            (root / "exec.ts").write_text(
                'import { exec } from "node:child_process";\n'
                'export function run() {\n'
                '  exec("ls");\n'
                '}\n')
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, pathlib.Path(td) / "policy.json",
                                           format="json"))
            out = buf.getvalue()
        self.assertEqual(code, 0)
        doc = __import__("json").loads(out)
        self.assertEqual(doc["findings"][0]["kind"], "exec")
        self.assertEqual(doc["findings"][0]["verb"], "exec.execute")


class MapSetCollectorTest(unittest.TestCase):
    """The Map/Set collector feeds db-write only: declared and
    constructed in-memory names are collected, everything else is not."""

    SRC = """
interface AttachedStore {
  files: FileStore;
  baseline: Map<string, string>;
  pendingDeletes: Map<string, number>;
}
const store = {
  baseline: new Map(),
  pendingDeletes: new Map(),
  files: new FileStore(),
};
const local = new Set();
const cache = new Map();
class Holder {
  items: Set<string>;
  cache = new Map();
}
store.sentShas = new Map();
this.cache = new Map();
x.catch(() => new Set());
let plain: string;
"""

    def _names(self):
        parser = cli._tsjs_parsers()["typescript"]
        tree = parser.parse(self.SRC.encode("utf-8"))
        return cli._tsjs_collect_mapset_names(
            tree.root_node, cli._TsjsFile(self.SRC.encode("utf-8")))

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_collects_declared_and_constructed_names(self):
        self.assertEqual(self._names(), {
            "baseline", "pendingdeletes", "local", "cache", "items",
            "sentShas".lower()})

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_does_not_collect_non_mapset_or_nested(self):
        names = self._names()
        self.assertNotIn("files", names)  # a real store client
        self.assertNotIn("plain", names)  # a non-Map/Set annotation
        self.assertNotIn("store", names)  # the holder, not a Map
        # The `new Set()` nested inside the .catch callback is not a
        # declaration, so it collects no name at all.
        self.assertNotIn("set", names)


class FileWalkTest(unittest.TestCase):
    """File collection is stdlib-only, so these run with or without the extra."""

    WRITE = 'export function f(){ return fetch("/x", { method: "POST" }); }\n'

    def _tree(self, root, rels):
        for rel in rels:
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(self.WRITE)

    def test_skip_dirs_and_test_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            skipped = ["node_modules/pkg/index.js", "dist/app.js", "build/app.js",
                       ".next/server/page.js", ".git/hooks/x.js",
                       "vendor/lib.js", "venv/lib/x.js", ".venv/x.js",
                       "src/__tests__/a.ts", "tests/a.ts", "src/a.test.ts",
                       "src/a.spec.tsx", "types/a.d.ts", "public/app.min.js",
                       "src/readme.md", "src/a.py"]
            kept = ["src/a.ts", "src/b.tsx", "src/c.js", "src/d.jsx",
                    "src/e.mjs", "src/f.cjs", "lib/distance.ts"]
            self._tree(root, skipped + kept)
            got = [str(p.relative_to(root))
                   for p in cli._tsjs_collect_files(root, [])]
        self.assertEqual(sorted(got), sorted(kept))

    def test_exclude_substring(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._tree(root, ["src/a.ts", "generated/b.ts"])
            got = [str(p.relative_to(root))
                   for p in cli._tsjs_collect_files(root, ["generated"])]
        self.assertEqual(got, ["src/a.ts"])

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_respects_gitignore_inside_git_repo(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text("generated/\n*.gen.ts\n")
            self._tree(root, ["src/a.ts", "generated/b.ts", "src/c.gen.ts",
                              "node_modules/x/y.js"])
            got = [str(p.relative_to(root))
                   for p in cli._tsjs_collect_files(root, [])]
        self.assertEqual(got, ["src/a.ts"])


class ResourceWriteTest(unittest.TestCase):
    """Regression for generated REST resource clients (twilio-style): the
    fixture has a version request pipeline plus a resource class and a
    factory-pattern list whose create/update/patch/remove methods route
    requests with an explicit write HTTP method. Only those methods are
    findings; fetch/list/get reads (even through pipeline calls) are not."""

    EXPECTED = {
        ("rest/account.ts", 52, "resource-write"),  # update()
        ("rest/account.ts", 56, "resource-write"),  # updateWithHttpInfo()
        ("rest/account.ts", 60, "resource-write"),  # remove() via Version.fetch
        ("rest/account.ts", 64, "resource-write"),  # removeWithHttpInfo()
        ("rest/account.ts", 68, "resource-write"),  # patch()
        ("rest/message.ts", 14, "resource-write"),  # factory create()
        ("rest/message.ts", 18, "resource-write"),  # factory remove()
    }

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_fixture_layout_flags_writes_not_reads(self):
        with tempfile.TemporaryDirectory() as td:
            root = _copy_fixtures(pathlib.Path(td) / "repo")
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        rest = {f for f in _findings(out) if f[0].startswith("rest/")}
        self.assertEqual(rest, self.EXPECTED, out)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_json_mode_reports_resource_finding(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            (root / "rest").mkdir(parents=True)
            (root / "rest" / "account.ts").write_text(
                "class Version {\n"
                "  update(opts: any) { return this.request(opts); }\n"
                "}\n"
                "class AccountContext {\n"
                "  constructor(private version: Version) {}\n"
                "  update() {\n"
                "    return this.version.update({ uri: \"/x\", method: \"post\" });\n"
                "  }\n"
                "  fetch() {\n"
                "    return this.version.fetch({ uri: \"/x\", method: \"get\" });\n"
                "  }\n"
                "}\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli.scan_cmd(_args(root, pathlib.Path(td) / "policy.json",
                                          format="json"))
            out = buf.getvalue()
        self.assertEqual(code, 0)
        doc = __import__("json").loads(out)
        self.assertEqual(doc["files_scanned"], 1)
        findings = doc["findings"]
        self.assertEqual(len(findings), 1, doc)
        f = findings[0]
        self.assertEqual((f["file"], f["line"], f["function"], f["verb"]),
                         ("rest/account.ts", 7, "update", "rest.update"))
        self.assertEqual((f["kind"], f["language"], f["gated"]),
                         ("http", "tsjs", False))
        self.assertIn('method: "post"', f["snippet"])


class MissingExtraTest(unittest.TestCase):
    BLOCK = [
        "  " + "-" * 64,
        "  WARNING: 2 TS/JS file(s) were seen but none were scanned.",
        "  The polyglot extra is not installed, so this report covers",
        "  Python only. Zero TS/JS findings is a coverage gap, not a",
        "  clean result.",
        "  Install it with: pip install 'pywrit[polyglot]'",
        "  " + "-" * 64,
    ]

    def _repo(self, root, with_python=True):
        (root / "web").mkdir()
        (root / "web" / "a.ts").write_text(FileWalkTest.WRITE)
        (root / "web" / "b.js").write_text(FileWalkTest.WRITE)
        if with_python:
            (root / "orders.py").write_text(
                'def create_order(db):\n    db.execute("INSERT INTO o VALUES (1)")\n')

    def _last_line(self, out):
        lines = [ln for ln in out.splitlines() if ln.strip()]
        return lines[-1] if lines else ""

    def test_prominent_block_once_and_python_still_scanned(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._repo(root)
            with mock.patch.dict(sys.modules, _BLOCK_EXTRA):
                self.assertEqual(cli._tsjs_parsers(), {})
                code, out = _run_scan(root)
        self.assertEqual(code, 0)
        for line in self.BLOCK:
            self.assertIn(line, out)
        self.assertEqual(
            out.count("WARNING: 2 TS/JS file(s) were seen but none were "
                      "scanned."), 1)
        self.assertNotIn("hint:", out)
        self.assertIn("write sites: 1 in 1 function(s)", out)
        self.assertIn("orders.create", out)
        self.assertNotIn("ts/js files scanned", out)
        self.assertEqual(self._last_line(out), GitHubAppLineTest.LINE)

    def test_normal_path_qualified_verdict_on_ts_only_repo(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._repo(root, with_python=False)
            with mock.patch.dict(sys.modules, _BLOCK_EXTRA):
                code, out = _run_scan(root)
        self.assertEqual(code, 0)
        for line in self.BLOCK:
            self.assertIn(line, out)
        # the bare verdict must not stand while TS/JS went unscanned
        self.assertIn("No write operations discovered in the files that "
                      "were scanned.", out)
        self.assertNotIn("\nNo write operations discovered.\n", out)
        self.assertEqual(self._last_line(out), GitHubAppLineTest.LINE)

    def test_score_path_block_and_qualified_verdict(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._repo(root, with_python=False)
            with mock.patch.dict(sys.modules, _BLOCK_EXTRA):
                code, out = _run_scan(root, score=True)
        self.assertEqual(code, 0)
        for line in self.BLOCK:
            self.assertIn(line, out)
        self.assertIn("No write operations discovered in the files that "
                      "were scanned.", out)
        self.assertNotIn("\nNo write operations discovered.\n", out)
        self.assertEqual(self._last_line(out), GitHubAppLineTest.LINE)

    def test_json_report_records_unscanned_tsjs(self):
        import json as j
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._repo(root, with_python=False)
            with mock.patch.dict(sys.modules, _BLOCK_EXTRA):
                code, out = _run_scan(root, format="json")
            self.assertEqual(code, 0, out)
            doc = j.loads(out)
        self.assertTrue(doc["tsjs_hint"])
        self.assertEqual(doc["tsjs_not_scanned"], {
            "reason": "missing_extra",
            "extra": "pywrit[polyglot]",
            "files": 2,
            "install_command": "pip install 'pywrit[polyglot]'",
        })
        self.assertEqual(doc["findings"], [])
        self.assertIn("github_app", doc)

    def test_python_only_repo_output_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "orders.py").write_text(
                'def create_order(db):\n    db.execute("INSERT INTO o VALUES (1)")\n')
            with mock.patch.dict(sys.modules, _BLOCK_EXTRA):
                code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertNotIn("hint:", out)
        self.assertNotIn("ts/js", out)
        self.assertTrue(out.startswith("writ scan: %s\n  files scanned: 1  skipped: 0\n"
                                       "  write sites: 1 in 1 function(s)\n"
                                       "  gated: 0/1 (0%%)\n  verbs discovered: 1\n"
                                       "    orders.create\n" % root.resolve()), out)


class NonProductScanTest(unittest.TestCase):
    """Axios-class noise: non-product paths are suppressed by default,
    counted per class with paths named, and restored by the flag."""

    WRITE = 'fetch("https://api.example.com/x", {method: "POST"})\n'

    def _layout(self, root):
        (root / "lib").mkdir(parents=True)
        (root / "lib" / "core.js").write_text(self.WRITE)
        for d in ("docs/scripts", "scripts", "sandbox", "examples"):
            p = root / d
            p.mkdir(parents=True)
            (p / "tool.js").write_text(self.WRITE)
        # plaid-node shape: a sandbox segment directly below resources/
        # is a generated-SDK API resource, not a demo sandbox, so it
        # stays reported while sandbox/tool.js above stays suppressed
        p = root / "src" / "api" / "resources" / "sandbox" / "client"
        p.mkdir(parents=True)
        (p / "Client.ts").write_text(self.WRITE)
        (root / "gulpfile.js").write_text(self.WRITE)
        (root / "lib" / "benchmark-utils.ts").write_text(self.WRITE)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_suppressed_by_default_and_restored_by_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._layout(root)
            res = cli._tsjs_scan(root, [])
            self.assertEqual(len(res["sites"]), 3)  # lib/core.js + benchmark-utils.ts + resources/sandbox Client.ts
            total = cli._tsjs_suppressed_total(res["suppressed"])
            self.assertEqual(total, 5)
            res2 = cli._tsjs_scan(root, [], include_non_product=True)
            self.assertEqual(len(res2["sites"]), 8)
            self.assertEqual(res2["suppressed"], {})

    def test_path_class_units(self):
        root = pathlib.Path("/repo")
        self.assertEqual(
            cli._tsjs_non_product_class(root / "docs" / "a.js", root), "docs")
        self.assertEqual(
            cli._tsjs_non_product_class(root / "gulpfile.js", root),
            "build-tooling")
        self.assertIsNone(
            cli._tsjs_non_product_class(root / "lib" / "benchmark-utils.ts",
                                        root))
        self.assertIsNone(
            cli._tsjs_non_product_class(root / "lib" / "core.js", root))
        # plaid-node cbac63d: resources/sandbox is an API resource
        self.assertIsNone(cli._tsjs_non_product_class(
            root / "src/api/resources/sandbox/client/Client.ts", root))
        self.assertEqual(cli._tsjs_non_product_class(
            root / "sandbox/client.js", root), "sandbox")
        self.assertEqual(cli._tsjs_non_product_class(
            root / "sandbox/resources/sandbox/client.ts", root), "sandbox")
        for rel in ("ecosystem-tests/cli.ts",
                    "packages/x/ecosystem-tests/harness.ts",
                    "e2e/checkout.ts", "packages/web/e2e/smoke.ts",
                    "e2e-tests/checkout.ts", "integration-tests/cli.ts",
                    "test-harness/run.ts", "test-harnesses/reset.ts",
                    "testProjects/bun/index.ts",
                    "packages/x/testProjects/types.ts",
                    "testProjects/types-cjs/typescriptTest.ts",
                    "packages/x/test/types/methods/apps.test-d.ts",
                    "apps.test-d.ts",
                    "app/widgets.test-d.tsx"):
            self.assertEqual(
                cli._tsjs_non_product_class(root / rel, root),
                "test-infra", rel)
        for rel in ("lib/ecosystem-tests-helper.ts", "lib/test-harness.ts",
                    "lib/e2e-utils.ts", "lib/testProjects-helper.ts",
                    "lib/testProjects.ts", "src/testProjectsClient.ts",
                    "lib/test-d-helper.ts"):
            self.assertIsNone(
                cli._tsjs_non_product_class(root / rel, root), rel)


class TestInfraScanTest(unittest.TestCase):
    """Test-harness fs-writes are suppressed by default under test-infra
    (issue: openai-node 1799f19, 23/251 write sites were mkdir /
    copyFile / unlink / rename in ecosystem-tests/cli.ts)."""

    WRITE = 'fetch("https://api.example.com/x", {method: "POST"})\n'
    HARNESS = (
        'import * as fs from "fs/promises";\n'
        'export async function prepareRuntime(dir: string) {\n'
        '  await fs.mkdir(dir, { recursive: true });\n'
        '  await fs.copyFile("fixture.bin", dir + "/fixture.bin");\n'
        '}\n'
        'export async function cleanRuntime(dir: string) {\n'
        '  await fs.unlink(dir + "/fixture.bin");\n'
        '}\n')
    HELPER = (
        'import * as fs from "fs";\n'
        'export function saveToken(t: string) {\n'
        '  fs.writeFileSync("/tmp/token", t);\n'
        '}\n')

    def _layout(self, root):
        (root / "lib").mkdir(parents=True)
        (root / "lib" / "core.js").write_text(self.WRITE)
        (root / "ecosystem-tests").mkdir(parents=True)
        (root / "ecosystem-tests" / "cli.ts").write_text(self.HARNESS)
        (root / "lib" / "ecosystem-tests-helper.ts").write_text(self.HELPER)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_suppressed_by_default_and_restored_by_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._layout(root)
            res = cli._tsjs_scan(root, [])
            # lib/core.js + the helper beside the harness stay reported
            self.assertEqual(len(res["sites"]), 2)
            total = cli._tsjs_suppressed_total(res["suppressed"])
            self.assertEqual(total, 3)
            self.assertEqual(set(res["suppressed"]), {"test-infra"})
            self.assertEqual(res["suppressed"]["test-infra"]["sites"], 3)
            res2 = cli._tsjs_scan(root, [], include_non_product=True)
            self.assertEqual(len(res2["sites"]), 5)
            self.assertEqual(res2["suppressed"], {})


class TypeTestScanTest(unittest.TestCase):
    """`.test-d.ts` type assertions are suppressed by default under
    test-infra (issue: node-slack-sdk c0f9d60 on pywrit 0.2.30, 4/16
    findings were db writes in apps.test-d.ts, where the calls sit
    inside expectError(...) type assertions and never execute)."""

    WRITE = 'fetch("https://api.example.com/x", {method: "POST"})\n'
    TYPE_ASSERTIONS = (
        "import { expectError } from 'tsd';\n"
        "const web = new WebClient('TOKEN');\n"
        "expectError(web.apps.user.connection.update());\n"
        "expectError(web.apps.user.connection.update({}));\n"
        "expectError(\n"
        "  web.apps.user.connection.update({ user_id: 'U1234' }),\n"
        ");\n"
        "expectError(\n"
        "  web.apps.user.connection.update({ status: 'connected' }),\n"
        ");\n")
    HELPER = (
        'export function updateRow(connection: any, id: string) {\n'
        '  connection.update(id);\n'
        '}\n')

    def _layout(self, root):
        (root / "lib").mkdir(parents=True)
        (root / "lib" / "core.js").write_text(self.WRITE)
        (root / "test" / "types" / "methods").mkdir(parents=True)
        (root / "test" / "types" / "methods" / "apps.test-d.ts").write_text(
            self.TYPE_ASSERTIONS)
        (root / "lib" / "test-d-helper.ts").write_text(self.HELPER)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_suppressed_by_default_and_restored_by_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._layout(root)
            res = cli._tsjs_scan(root, [])
            # lib/core.js + the helper beside the suffix stay reported
            self.assertEqual(len(res["sites"]), 2)
            total = cli._tsjs_suppressed_total(res["suppressed"])
            self.assertEqual(total, 4)
            self.assertEqual(set(res["suppressed"]), {"test-infra"})
            self.assertEqual(res["suppressed"]["test-infra"]["sites"], 4)
            files = res["suppressed"]["test-infra"]["files"]
            self.assertEqual(list(files.values()), [4])
            self.assertTrue(any(k.endswith("test/types/methods/apps.test-d.ts")
                                for k in files))
            res2 = cli._tsjs_scan(root, [], include_non_product=True)
            self.assertEqual(len(res2["sites"]), 6)
            self.assertEqual(res2["suppressed"], {})


class TestProjectsScanTest(unittest.TestCase):
    """Multi-runtime type-test projects are suppressed by default under
    test-infra (issue: stripe-node f4d501c on pywrit 0.2.29, 20/211 write
    sites were sdk-kind client calls in testProjects/{bun,cjs,mjs,
    mjs-ts,esbuild,cloudflare-worker,types,types-cjs})."""

    WRITE = 'fetch("https://api.example.com/x", {method: "POST"})\n'
    TYPE_TEST = (
        'import Stripe from "stripe";\n'
        'const stripe = new Stripe("sk_test_123");\n'
        'async function exampleFunction(args) {\n'
        '  await stripe.v1.paymentIntents.create(args);\n'
        '  await stripe.customers.del(args.id);\n'
        '}\n')
    HELPER = (
        'import * as fs from "fs";\n'
        'export function saveToken(t: string) {\n'
        '  fs.writeFileSync("/tmp/token", t);\n'
        '}\n')

    def _layout(self, root):
        (root / "lib").mkdir(parents=True)
        (root / "lib" / "core.js").write_text(self.WRITE)
        (root / "testProjects" / "bun").mkdir(parents=True)
        (root / "testProjects" / "bun" / "index.ts").write_text(self.TYPE_TEST)
        (root / "lib" / "testProjects-helper.ts").write_text(self.HELPER)

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_suppressed_by_default_and_restored_by_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            self._layout(root)
            res = cli._tsjs_scan(root, [])
            # lib/core.js + the helper beside the project stay reported
            self.assertEqual(len(res["sites"]), 2)
            total = cli._tsjs_suppressed_total(res["suppressed"])
            self.assertEqual(total, 2)
            self.assertEqual(set(res["suppressed"]), {"test-infra"})
            self.assertEqual(res["suppressed"]["test-infra"]["sites"], 2)
            files = res["suppressed"]["test-infra"]["files"]
            self.assertEqual(list(files.values()), [2])
            self.assertTrue(any(k.endswith("testProjects/bun/index.ts")
                                for k in files))
            res2 = cli._tsjs_scan(root, [], include_non_product=True)
            self.assertEqual(len(res2["sites"]), 4)
            self.assertEqual(res2["suppressed"], {})


class GitHubAppLineTest(unittest.TestCase):
    """Regression: every scan report ends with the GitHub App line.

    The local scan is invisible by design; the GitHub App is the visible
    surface. The text report's last line points at it on every outcome
    (findings found, zero findings, suppressed-only, --score), and the
    JSON report carries the same pointer under `github_app`.
    """

    LINE = ("Run this scan on every push and pull request with the Writ "
            "GitHub App: check runs on each change, history in the portal. "
            "Install: https://github.com/apps/writ-scanner "
            "(guide: https://docs.withwrit.com/git-hub-app)")

    FINDING_REPO = {
        "app.py": ('import requests\n\n\n'
                   'def send(url):\n'
                   '    return requests.post(url, json={})\n'),
    }
    CLEAN_REPO = {
        "app.py": ('def read():\n'
                   '    return open("/tmp/x").read()\n'),
    }

    def _repo(self, root, files):
        for rel, src in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src)

    def _last_line(self, out):
        lines = [ln for ln in out.splitlines() if ln.strip()]
        return lines[-1] if lines else ""

    def test_findings_found_run_ends_with_app_line(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            self._repo(root, self.FINDING_REPO)
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertIn("write sites: 1 in 1 function(s)", out)
        self.assertEqual(self._last_line(out), self.LINE)

    def test_zero_findings_run_ends_with_app_line(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            self._repo(root, self.CLEAN_REPO)
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertIn("write sites: 0 in 0 function(s)", out)
        self.assertEqual(self._last_line(out), self.LINE)

    def test_score_only_run_ends_with_app_line(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            self._repo(root, self.FINDING_REPO)
            code, out = _run_scan(root, score=True)
        self.assertEqual(code, 0)
        self.assertEqual(self._last_line(out), self.LINE)

    def test_json_report_carries_github_app_field(self):
        import json as j
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            self._repo(root, self.FINDING_REPO)
            code, out = _run_scan(root, format="json")
            self.assertEqual(code, 0, out)
            app = j.loads(out)["github_app"]
        self.assertEqual(app, {
            "install_url": "https://github.com/apps/writ-scanner",
            "docs_url": "https://docs.withwrit.com/git-hub-app",
            "note": ("Run this scan on every push and pull request with "
                     "the Writ GitHub App: check runs on each change, "
                     "history in the portal."),
        })

    @unittest.skipUnless(HAVE_EXTRA, "polyglot extra not installed")
    def test_suppressed_only_run_ends_with_app_line(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            self._repo(root, {
                "docs/scripts/tool.js": NonProductScanTest.WRITE * 3,
            })
            code, out = _run_scan(root)
        self.assertEqual(code, 0)
        self.assertIn("ts/js write sites: 0 in 0 function(s)", out)
        self.assertIn("ts/js non-product: 3 site(s) suppressed", out)
        self.assertEqual(self._last_line(out), self.LINE)


class CliSyncTest(unittest.TestCase):
    def test_download_copy_is_byte_identical(self):
        web = HERE.parent.parent / "gate" / "web" / "writ"
        if not web.exists():
            self.skipTest("gate/web/writ not present")
        self.assertEqual(web.read_bytes(),
                         (HERE.parent / "src" / "pywrit" / "cli.py").read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
