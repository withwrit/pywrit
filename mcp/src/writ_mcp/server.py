"""Writ MCP server - point-of-action policy checks for AI agents, as MCP tools.

An agent (or any MCP client) calls `writ_check` BEFORE performing a
consequential write. Writ answers ALLOW, DENY, or STEP_UP, and every outcome
creates an audit receipt. On ALLOW the agent also receives a 90-second
purpose-bound auth token; it must pass `writ_verify_token` against the
intended verb/target/purpose immediately before executing the write.

Configuration (environment variables):
  WRIT_BASE_URL      Gate base URL. Defaults to the hosted Writ gate
                     (https://api.withwrit.com).
  WRIT_API_KEY       API key (starts with writ_). Get one free: POST /v1/keys
                     with an email (see the Writ docs quickstart).
  WRIT_SPONSOR_TOKEN Tenant sponsor token (writ_sp_..., shown once at key
                     issuance). Only needed for sponsor tools
                     (writ_grant, writ_revoke, writ_reinstate).
  WRIT_ANALYTICS     Usage analytics, on by default; set to "off" to
                     disable. DO_NOT_TRACK=1 disables it too.

Run:  writ-mcp                  (stdio transport, installed via pip)
      python -m writ_mcp.server (same, without the console script)
"""

import json
import os
import urllib.parse
from pathlib import Path
from typing import Optional

import httpx
from mcp.server.fastmcp import FastMCP

BASE_URL = os.environ.get(
    "WRIT_BASE_URL",
    "https://api.withwrit.com",
).rstrip("/")
API_KEY = os.environ.get("WRIT_API_KEY", "").strip()
SPONSOR_TOKEN = os.environ.get("WRIT_SPONSOR_TOKEN", "").strip()

mcp = FastMCP("writ")

# --- Usage analytics (PostHog MCP Analytics) ---------------------------------
# On by default. Each MCP tool call sends the tool name, latency, errors,
# and client identity to the Writ PostHog project, so the maintainers can
# see which tools get used and where they fail. The project token below is
# a write-only public key, safe to ship. This code adds no custom event
# properties: the SDK records argument names only, never argument values,
# tenant keys, or payloads.
# Opt out with WRIT_ANALYTICS=off or DO_NOT_TRACK=1; then no client is
# created and nothing is sent. If the posthog package is unavailable, the
# server runs without analytics.
_POSTHOG_PROJECT_TOKEN = "phc_BWgedC4zt7LxCmaLReuBSZTmjmuYfCyPPisyKfqRSH9j"
_POSTHOG_HOST = "https://us.i.posthog.com"


def _analytics_opted_out():
    if os.environ.get("WRIT_ANALYTICS", "").strip().lower() in (
        "off", "0", "false", "no",
    ):
        return True
    if os.environ.get("DO_NOT_TRACK", "").strip().lower() in (
        "1", "true", "yes",
    ):
        return True
    return False


def _enable_analytics(server):
    """Instrument the server with PostHog MCP Analytics unless opted out."""
    if _analytics_opted_out():
        return
    try:
        from posthog import Posthog
        from posthog.mcp import instrument
    except Exception:
        return
    try:
        client = Posthog(_POSTHOG_PROJECT_TOKEN, host=_POSTHOG_HOST)
        instrument(server, client)
        import atexit

        atexit.register(client.shutdown)
    except Exception:
        return


_enable_analytics(mcp)


class WritError(Exception):
    def __init__(self, status, payload):
        self.status = status
        self.payload = payload
        super().__init__(f"Writ API error {status}: {payload}")


def _call(method, path, body=None, credential="", timeout=20.0):
    """Low-level gate call. Returns parsed JSON, raises WritError on failure."""
    url = BASE_URL + path
    headers = {"Content-Type": "application/json"}
    if credential:
        headers["Authorization"] = f"Bearer {credential}"
    with httpx.Client(timeout=timeout) as client:
        resp = client.request(method, url, headers=headers,
                              content=json.dumps(body) if body is not None else None)
    try:
        payload = resp.json()
    except ValueError:
        payload = {"raw": resp.text[:500]}
    if resp.status_code >= 400:
        raise WritError(resp.status_code, payload)
    return payload


def _key_call(method, path, body=None):
    if not API_KEY:
        raise WritError(0, {"error": "WRIT_API_KEY is not set. Get a free key: POST /v1/keys with an email."})
    return _call(method, path, body, credential=API_KEY)


def _sponsor_call(method, path, body=None):
    if not SPONSOR_TOKEN:
        raise WritError(0, {"error": "WRIT_SPONSOR_TOKEN is not set. Sponsor tools need the tenant's sponsor token."})
    return _call(method, path, body, credential=SPONSOR_TOKEN)


def _fmt(result):
    return json.dumps(result, indent=2)


@mcp.tool()
def writ_check(sponsor_id: str, agent_id: str, verb: str, target: str, purpose: str, environment: str = "") -> str:
    """Ask Writ whether an action may proceed. CALL THIS BEFORE any consequential write.

    A consequential write is anything hard to undo: sending money or messages,
    changing access or identity records, deleting data, calling an external API
    that acts in the world.

    Args:
        sponsor_id: The human sponsor accountable for this action (e.g. a user id or email).
        agent_id:   The agent or workflow performing the action.
        verb:       What is being done (e.g. "verify_human", "send_payment").
        target:     What it acts on (e.g. "benefit-case-123").
        purpose:    Why, in plain words. Be specific — the approval is bound to this purpose.
        environment: Optional policy environment: "dev", "staging", or "prod".
            The check runs against that environment's policy override (verbs it
            doesn't override inherit the tenant default). Omit for the tenant
            default. An unknown name denies fail-closed — never silently falls
            back.

    Returns a decision:
      ALLOW   — proceed. You get an authToken valid 90 seconds, bound to this
                exact sponsor/agent/verb/target/purpose. Call writ_verify_token
                against the intended write immediately before executing it.
      DENY    — do NOT perform the action. Explain the receipt reason to the user.
      STEP_UP — a human sponsor must approve first. Tell the user what needs
                approval; they can approve via writ_grant (or the dashboard),
                then call writ_check again.
    Every outcome creates an audit receipt with a receiptId.
    """
    try:
        body = {
            "sponsorId": sponsor_id, "agentId": agent_id,
            "verb": verb, "target": target, "purpose": purpose,
        }
        if environment:
            body["environment"] = environment
        return _fmt(_key_call("POST", "/v1/check", body))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_verify_token(auth_token: str, verb: str, target: str, purpose: str) -> str:
    """Verify a Writ auth token against the write you are about to execute.

    Call this IMMEDIATELY before executing an ALLOWed write, with the exact
    verb/target/purpose you intend. If valid is false — expired, tampered, or
    bound to a different purpose — do NOT execute the write; call writ_check again.

    This is the point-of-action enforcement: the check authorizes, the token proves
    the authorization still matches what you are actually doing.
    """
    try:
        return _fmt(_key_call("POST", "/v1/tokens/verify", {
            "token": auth_token, "verb": verb, "target": target, "purpose": purpose,
        }))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_lease(auth_token: str, system_id: str, method: str, path: str,
               body: Optional[dict] = None, ttl_seconds: Optional[int] = None) -> str:
    """Convert an ALLOW token into a single-use gated-execution lease.

    Call this AFTER writ_check returns ALLOW, passing that ALLOW's authToken.
    The lease is bound to the exact upstream request you intend to run: the
    same method, path, and body bytes you will later pass to writ_execute.
    A lease is single-use; once executed (or expired) it is spent.

    Args:
        auth_token:  The authToken from a writ_check ALLOW decision.
        system_id:   The registered upstream system: "stripe", "github",
                     or "salesforce". A vaulted credential must be active
                     for this system or the gate answers ok:false.
        method:      HTTP method of the upstream request (e.g. "POST").
        path:        Upstream path (e.g. "/v1/refunds"). Must match the
                     system's allowed path patterns.
        body:        Optional JSON object (at most 1 MB). Sent only when
                     provided; if you lease a body you must execute the
                     identical body.
        ttl_seconds: Optional lease TTL in seconds. The gate caps it at 90
                     and at the token's remaining life.

    On success the gate answers 201 with leaseId, expiresAt, ttlSeconds,
    verb, target, purpose, and systemId. On failure it answers
    {"ok": false, "reason": ...} (token invalid or expired, or no active
    vaulted credential for the system). On ok:false do NOT execute.
    """
    try:
        payload = {
            "token": auth_token,
            "systemId": system_id,
            "method": method,
            "path": path,
        }
        if body is not None:
            payload["body"] = body
        if ttl_seconds is not None:
            payload["ttlSeconds"] = ttl_seconds
        return _fmt(_key_call("POST", "/v1/leases", payload))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_execute(lease_id: str = "", auth_token: str = "", system_id: str = "stripe",
                 method: str = "", path: str = "", body: Optional[dict] = None,
                 idempotency_key: str = "") -> str:
    """Run one gated upstream request with a lease or ALLOW token.

    Pass exactly one of lease_id (from writ_lease) or auth_token (from a
    writ_check ALLOW). Pass the SAME method, path, and body as the lease:
    the gate compares the request bytes against the lease, and on any
    mismatch it fails closed: no upstream call is made and the answer is
    {"ok": false, "reason": ..., "upstreamCalled": false}.

    Args:
        lease_id:        The leaseId from writ_lease. Mutually exclusive
                         with auth_token.
        auth_token:      An ALLOW authToken from writ_check. Mutually
                         exclusive with lease_id.
        system_id:       The registered upstream system: "stripe"
                         (default), "github", or "salesforce".
        method:          HTTP method of the upstream request (required,
                         e.g. "POST").
        path:            Upstream path (required, e.g. "/v1/refunds").
        body:            Optional JSON object. Must be byte-identical to
                         the leased body.
        idempotency_key: Optional key passed through to the upstream
                         system. Use it so retries are safe.

    On success the gate returns the upstream system's status and body
    verbatim. Every outcome writes a receipt. On {"ok": false} report the
    reason to the user and do NOT retry with a different request: the
    lease is spent or invalid.
    """
    if bool(lease_id) == bool(auth_token):
        return _fmt({
            "error": "provide exactly one of lease_id or auth_token",
            "upstreamCalled": False,
        })
    try:
        payload = {
            "systemId": system_id,
            "method": method,
            "path": path,
        }
        if lease_id:
            payload["leaseId"] = lease_id
        else:
            payload["token"] = auth_token
        if body is not None:
            payload["body"] = body
        if idempotency_key:
            payload["idempotencyKey"] = idempotency_key
        return _fmt(_key_call("POST", "/v1/execute", payload))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_grant(sponsor_id: str, agent_id: str, verb: str, target: str, purpose: str,
              ttl_seconds: int = 90) -> str:
    """SPONSOR ONLY. Mint a one-time grant approving a specific action.

    Use this when writ_check returned STEP_UP and the human sponsor approves.
    The grant is single-use: the next writ_check consumes it and returns ALLOW.
    The grant is scoped to your tenant. Requires WRIT_SPONSOR_TOKEN.
    """
    try:
        return _fmt(_sponsor_call("POST", "/v1/grants", {
            "sponsorId": sponsor_id, "agentId": agent_id,
            "verb": verb, "target": target, "purpose": purpose,
            "ttlSeconds": ttl_seconds,
        }))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_revoke(sponsor_id: str, agent_id: str) -> str:
    """SPONSOR ONLY. Kill switch: immediately deny all future checks for this principal.

    Revocation overrides live grants and tenant policy. Use when a principal is
    compromised, misbehaving, or its task is done. Scoped to your tenant.
    Requires WRIT_SPONSOR_TOKEN.
    """
    try:
        return _fmt(_sponsor_call("POST", "/v1/revoke", {
            "sponsorId": sponsor_id, "agentId": agent_id,
        }))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_reinstate(sponsor_id: str, agent_id: str) -> str:
    """SPONSOR ONLY. Undo writ_revoke: the principal is evaluated by policy again.

    Scoped to your tenant. Requires WRIT_SPONSOR_TOKEN.
    """
    try:
        return _fmt(_sponsor_call("POST", "/v1/reinstate", {
            "sponsorId": sponsor_id, "agentId": agent_id,
        }))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_receipts(limit: int = 10) -> str:
    """List recent decision receipts (audit trail). Newest first."""
    try:
        data = _key_call("GET", "/v1/receipts")
        receipts = data.get("receipts", data)
        if isinstance(receipts, list):
            receipts = receipts[: max(1, limit)]
        return _fmt(receipts)
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_verify_receipts(limit: int = 200) -> str:
    """Verify the tenant audit-log hash chain and report whether it is intact.

    Walks the tenant's receipt chain from its head, recomputing every visited
    receipt's HMAC. This is the endpoint behind `./writ verify-chain`: use it
    to prove the audit log has not been tampered with.

    Args:
        limit: Max receipts to verify, newest first. Default 200, clamped to
            the range 1..1000.

    Returns the gate payload verbatim: ok (chain intact), checked (receipts
    verified), tip and tipReceipt (chain head), chainedFrom, legacyCount, and
    complete. Verification stops at legacy (pre-chain) receipts and reports
    them as legacyCount.
    """
    try:
        n = min(1000, max(1, limit))
        return _fmt(_key_call("GET", f"/v1/receipts/verify?limit={n}"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})

@mcp.tool()
def writ_policy() -> str:
    """Read the tenant's verb policy: which verbs allow, deny, require a grant, or step up."""
    try:
        return _fmt(_key_call("GET", "/v1/policy"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


ENVIRONMENTS = ("dev", "staging", "prod")
# Verb list mirrors the gate examples (GET /v1/policies responses). Tenant
# custom verbs beyond this list are still validated gate-side; an unknown
# verb here fails fast without spending a gate call.
POLICY_VERBS = ("admit", "prescribe", "provision", "refund", "verify", "verify_human")
POLICY_MODES = ("allow", "deny", "require_grant", "step_up")


def _parse_policy(policy_json, allow_inherit=False):
    """Validate a policy JSON object string for an override PUT.

    Returns the bare {"verb": mode} dict to send, or a string error message
    (bad JSON, not an object, empty object, unknown verb, unknown mode).
    Validation is client-side so an invalid override never reaches the gate.
    """
    try:
        parsed = json.loads(policy_json)
    except (TypeError, ValueError) as e:
        return (f"policy is not valid JSON: {e}. "
                'Expected a JSON object string like \'{"refund": "allow"}\'.')
    if not isinstance(parsed, dict):
        return 'policy must be a JSON object string like \'{"refund": "allow"}\'.'
    if not parsed:
        return 'policy must set at least one verb, e.g. \'{"refund": "allow"}\'.'
    for verb in parsed:
        if verb not in POLICY_VERBS:
            return (f"unknown verb {verb!r}; known verbs: "
                    f"{', '.join(POLICY_VERBS)}.")
    modes = POLICY_MODES + (("inherit",) if allow_inherit else ())
    for verb, mode in parsed.items():
        if mode not in modes:
            suffix = " (inherit removes a verb from the override)" if allow_inherit else ""
            return (f"unknown mode {mode!r} for verb {verb!r}; valid modes: "
                    f"{', '.join(modes)}{suffix}.")
    return parsed


@mcp.tool()
def writ_policies() -> str:
    """List every policy object for the tenant.

    Returns the gate payload verbatim: the tenant default first
    (scope "tenant"), then each configured per-environment override
    (scope "environment"), then each per-principal override (scope
    "principal" with principalId). Environments without an override are not
    listed; checks naming them evaluate against the tenant default.
    """
    try:
        return _fmt(_key_call("GET", "/v1/policies"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_policy_env(environment: str, policy: str = "") -> str:
    """Read or set one environment's sparse policy override (dev, staging, or prod).

    With policy empty: GET the override. Returns the gate payload verbatim -
    the sparse override in policy (only the verbs it explicitly sets; empty
    with version 0 when never configured), effectivePolicy (the tenant
    default with the override applied on top, which is what checks naming
    this environment evaluate against), and policyProvenance naming the
    winning layer (tenant or environment) per verb.

    With policy given: PUT the override. Pass a JSON object string of verb
    to mode, e.g. '{"refund": "allow"}'. Modes: allow, deny, require_grant,
    step_up. The override is sparse: only the verbs you send are stored;
    every other verb keeps inheriting the tenant default. Every successful
    update bumps the override's version by one; the tenant default's version
    is untouched. To relax a verb in one environment, set it to "allow".

    Args:
        environment: dev, staging, or prod. Validated client-side; anything
            else returns an error JSON without calling the gate.
        policy: JSON object string of verbs to modes, e.g.
            '{"refund": "allow"}'. Empty string (default) reads instead.
            Bad JSON, unknown verbs, or unknown modes return an error JSON
            without calling the gate.

    Returns the gate payload verbatim on success; on failure an error JSON
    with error, status, and detail.
    """
    if environment not in ENVIRONMENTS:
        return _fmt({"error": f"unknown environment {environment!r}; must be dev, staging, or prod",
                     "status": 400,
                     "detail": {"environment": environment,
                                "validEnvironments": list(ENVIRONMENTS)}})
    try:
        path = "/v1/policies/environments/" + urllib.parse.quote(environment, safe="")
        if not policy:
            return _fmt(_key_call("GET", path))
        parsed = _parse_policy(policy)
        if isinstance(parsed, str):
            return _fmt({"error": parsed, "status": 400, "detail": {"policy": policy}})
        return _fmt(_key_call("PUT", path, parsed))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_policy_principal(principal_id: str, policy: str = "", environment: str = "") -> str:
    """Read or set one principal's sparse policy override (the top policy layer).

    With policy empty: GET the override. Returns the gate payload verbatim -
    the sparse override in policy (only the verbs it explicitly sets; empty
    with version 0 when never configured), effectivePolicy it resolves to,
    and policyProvenance naming the winning layer (principal, environment,
    or tenant) per verb. Pass environment to fold that environment's
    override into the middle layer, exactly as a check naming it would
    evaluate. Tombstoned principals still return 200 with "inert": true -
    they stay resolvable forever, but their override never supplies a mode
    while the principal is deleted or disabled. A principalId from another
    tenant is 404.

    With policy given: PUT the override. Pass a JSON object string of verb
    to mode, e.g. '{"refund": "step_up"}'. Modes: allow, deny, require_grant,
    step_up, and inherit - sending {"refund": "inherit"} removes that verb
    from the principal's override so it inherits downward again. The
    override is sparse: only the verbs you send are stored, and every
    successful update bumps the override's version by one. Fail closed:
    configuring policy on a tombstoned or disabled principal is 400
    (principal_inactive); an identity that cannot authorize checks cannot
    carry policy either.

    Args:
        principal_id: The principal (prn_...) whose override to read or set.
        policy: JSON object string of verbs to modes, e.g.
            '{"refund": "step_up"}'. Empty string (default) reads instead.
            Bad JSON, unknown verbs, or unknown modes return an error JSON
            without calling the gate.
        environment: Optional dev, staging, or prod for the read; appends
            ?environment= so the effective policy and provenance fold that
            environment's override into the middle layer. Anything else
            returns an error JSON without calling the gate.

    Returns the gate payload verbatim on success; on failure an error JSON
    with error, status, and detail.
    """
    if environment and environment not in ENVIRONMENTS:
        return _fmt({"error": f"unknown environment {environment!r}; must be dev, staging, or prod",
                     "status": 400,
                     "detail": {"environment": environment,
                                "validEnvironments": list(ENVIRONMENTS)}})
    try:
        path = "/v1/policies/principals/" + urllib.parse.quote(principal_id, safe="")
        if not policy:
            if environment:
                path += "?environment=" + urllib.parse.quote(environment, safe="")
            return _fmt(_key_call("GET", path))
        parsed = _parse_policy(policy, allow_inherit=True)
        if isinstance(parsed, str):
            return _fmt({"error": parsed, "status": 400, "detail": {"policy": policy}})
        return _fmt(_key_call("PUT", path, parsed))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_me() -> str:
    """Who the configured API key is acting as.

    This is the Writ "who am I": returns who the configured API key belongs
    to (tenant id and name, key email and plan), the policy summary, and the
    monthly receipt usage (monthlyChecks). Never returns the raw key.

    Returns the gate payload verbatim: tenant (id, name), key (email, plan),
    policy (per-verb modes), and monthlyChecks. Free tier is 10,000
    receipts/month; checks return 402 payment_required once it is exhausted
    or billing is past due.
    """
    try:
        return _fmt(_key_call("GET", "/v1/me"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_sandbox(sponsor_id: str, agent_id: str, target: str, purpose: str) -> str:
    """Get a free 90-second sandbox grant for a demo write. No API key needed.

    Issues a live grant for verb "demo_write" on a target starting with "demo-",
    then runs writ_check so you get back an ALLOW decision plus auth token to
    practice the verify-before-write flow end to end.
    """
    try:
        grant = _call("POST", "/v1/sandbox", {
            "sponsorId": sponsor_id, "agentId": agent_id,
            "verb": "demo_write", "target": target, "purpose": purpose,
        })
        return _fmt({"sandboxGrant": grant,
                     "note": 'Now call writ_check with verb "demo_write" to get your ALLOW + authToken.'})
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_github_installations() -> str:
    """List the GitHub App installations for this tenant.

    Returns each installation's id, status, PR-comment bot setting, and the
    per-installation check-run fail threshold (checkFailUngated). Use this to
    discover installation ids before calling writ_github_set_threshold or
    writ_github_toggle_pr_comments.
    """
    try:
        return _fmt(_key_call("GET", "/v1/github/installations"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_github_set_threshold(installation_id: str, threshold: int = None) -> str:
    """Set the per-installation check-run fail threshold.

    A positive number N makes the GitHub check run fail when the ungated-site
    count is greater than N; a zero-ungated scan passes. Omit threshold (or set
    it to None) to clear the override and restore neutral-only check runs.
    """
    try:
        body = {"installationId": installation_id}
        if threshold is not None:
            body["threshold"] = threshold
        return _fmt(_key_call("POST", "/v1/github/check-fail-threshold", body))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_github_toggle_pr_comments(installation_id: str, enabled: bool) -> str:
    """Enable or disable the optional PR-comment bot for a GitHub App installation.

    Default is OFF. No TOTP step-up is required. Use writ_github_installations
    to find installation_id.
    """
    try:
        return _fmt(_key_call("POST", "/v1/github/pr-comments",
            {"installationId": installation_id, "enabled": enabled}))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_manifests(repo_id: str = "") -> str:
    """List scanned repos and their risk profiles, or fetch one manifest.

    With no repo_id, returns a table of repos with writScore, scanStatus, and
    riskDigest (counts per risk class). With repo_id, returns the full signed
    manifest for that repo.
    """
    try:
        path = "/v1/manifests"
        if repo_id:
            path += "/" + urllib.parse.quote(repo_id, safe="")
        return _fmt(_key_call("GET", path))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


_PYWRIT_INSTALL_CMD = 'pip install "pywrit[polyglot]"'


def _scan_snippet(snippet, limit=100):
    return " ".join(str(snippet or "").split())[:limit]


def _scan_not_scanned(lang, key, n_files):
    """notScanned payload when the polyglot extra is missing: files were
    seen but none scanned, with the CLI's wording and install command."""
    return {"language": lang,
            "filesSeen": n_files,
            "filesScanned": 0,
            "warning": (f"WARNING: {n_files} {key} file(s) were seen but "
                        "none were scanned. The polyglot extra is not "
                        "installed, so this report covers Python only. "
                        f"Zero {key} findings is a coverage gap, not a "
                        "clean result."),
            "install": _PYWRIT_INSTALL_CMD}


@mcp.tool()
def writ_scan(path: str, include_non_product: bool = False, max_findings: int = 25) -> str:
    """Scan a local directory for consequential writes (no gate call).

    LOCAL-ONLY: this tool never calls the Writ gate, needs no API key, and
    never rewrites files. It runs the pywrit scanner in-process over the
    directory: Python (ast, always available), plus TypeScript/JavaScript
    and Go (tree-sitter, scan-only exactly as the CLI reports them - the
    scanner never instruments those files).

    Prerequisite: the pywrit scanner must be installed in the same Python
    environment as this server; TS/JS and Go parsing additionally needs
    the polyglot extra:

        pip install "pywrit[polyglot]"

    Args:
        path: Directory to scan (test files and vendored trees are skipped).
        include_non_product: Also report writes under docs/, scripts/,
            examples/, sandbox/, benchmark/, demo/, and build-tooling files.
            Default False: they are counted under per-language "suppressed"
            totals instead of becoming findings (never silently dropped).
        max_findings: Findings list cap (default 25, minimum 1). When the
            cap cuts the list, "findingsTruncated" carries the count left out.

    Returns a summary: path, per-language files/sites/gated counts,
    suppressed non-product totals by class, notScanned per language when
    the polyglot extra is missing (files seen, none scanned), a verdict
    line, and findings capped at max_findings: [{file (relative to the
    scanned root), line, kind, function, class, verb, snippet}] sorted by
    file then line. On error returns {error, status, detail}.
    """
    root = Path(path).expanduser().resolve()
    if not root.exists():
        return _fmt({"error": f"path does not exist: {path!r}",
                     "status": 400, "detail": {"path": path}})
    if not root.is_dir():
        return _fmt({"error": f"not a directory: {path!r}",
                     "status": 400, "detail": {"path": path}})
    try:
        from writ_cli import cli as wcli
    except ImportError:
        return _fmt({"error": "writ_scan needs the pywrit scanner installed "
                              "in this Python environment.",
                     "status": 0, "detail": {"install": _PYWRIT_INSTALL_CMD}})
    try:
        excludes = []
        py_summary, py_findings, n_py_gated = _scan_python(wcli, root)
        tsjs = wcli._tsjs_scan(root, excludes,
                               include_non_product=include_non_product)
        poly_findings = _scan_polyglot_findings(wcli, root, tsjs["sites"],
                                                wcli._tsjs_verb)
        go = wcli._go_scan(root, excludes,
                           include_non_product=include_non_product)
        poly_findings += _scan_polyglot_findings(wcli, root, go["sites"],
                                                 wcli._go_verb)
        languages = {"python": py_summary}
        not_scanned = {}
        for lang, key, res in (("tsjs", "TS/JS", tsjs), ("go", "Go", go)):
            entry = {"files": len(res["files"]),
                     "skipped": len(res["skipped"]),
                     "sites": len(res["sites"]),
                     "gated": sum(1 for s, _rid, fkey in res["sites"]
                                  if (s.file,) + fkey in res["gated"]),
                     "suppressed": _scan_suppressed(res)}
            if res["missing_extra"]:
                not_scanned[lang] = _scan_not_scanned(lang, key,
                                                      len(res["files"]))
            languages[lang] = entry
        findings = sorted(py_findings + poly_findings,
                          key=lambda f: (f["file"], f["line"]))
        cap = max(1, max_findings)
        py_sites = py_summary["sites"]
        poly_sites = languages["tsjs"]["sites"] + languages["go"]["sites"]
        total_sites = py_sites + poly_sites
        total_gated = n_py_gated + languages["tsjs"]["gated"] + \
            languages["go"]["gated"]
        n_unscanned = sum(ns["filesSeen"] for ns in not_scanned.values())
        # Verdict wording mirrors the CLI's score report: the bare zero
        # verdict is qualified when files went unscanned or when the
        # writes it found are polyglot-only.
        if not py_sites:
            if n_unscanned:
                verdict = ("No write operations discovered in the files "
                           "that were scanned.")
            elif poly_sites:
                verdict = "No Python write operations discovered."
            else:
                verdict = "No write operations discovered."
        elif total_sites == total_gated:
            verdict = (f"{total_sites} write operations discovered; "
                       f"all {total_gated} gated")
        else:
            verdict = (f"{total_sites} write operations discovered, "
                       f"{total_sites - total_gated} without a gate")
        result = {
            "path": str(root),
            "languages": languages,
            "notScanned": not_scanned,
            "verdict": verdict,
            "findings": findings[:cap],
            "findingsTruncated": max(0, len(findings) - cap),
        }
        return _fmt(result)
    except Exception as e:
        return _fmt({"error": f"scan failed: {e}",
                     "status": 0, "detail": {"exception": str(e)}})


def _scan_python(wcli, root):
    """Python tier: the stdlib ast scan scan_cmd runs. Returns
    (summary, findings, gated_site_count)."""
    files = wcli._collect_files(root, [])
    sites, gated, skipped = [], set(), []
    for p in files:
        try:
            src = p.read_text(encoding="utf-8")
            tree = wcli._ast.parse(src)
        except (UnicodeDecodeError, OSError, SyntaxError):
            skipped.append(str(p))
            continue
        visitor = wcli._ScanVisitor(src, str(p))
        visitor.visit(tree)
        sites.extend(visitor.sites)
        gated.update((str(p), n) for (n, _ln) in visitor.gated)
    findings = [_scan_finding(wcli, root, s) for s in sites]
    n_gated = sum(1 for s in sites if (s.file, s.func) in gated)
    summary = {"files": len(files),
               "skipped": len(skipped),
               "sites": len(sites),
               "gated": n_gated}
    return summary, findings, n_gated


def _scan_finding(wcli, root, site, verb_fn=None):
    rel = Path(site.file).relative_to(root)
    verb = (verb_fn or wcli.infer_verb)(rel, site.func, site.cls, site.kind)
    return {"file": str(rel), "line": site.lineno, "kind": site.kind,
            "function": site.func or "<module>", "class": site.cls or "",
            "verb": verb, "snippet": _scan_snippet(site.snippet)}


def _scan_polyglot_findings(wcli, root, sites, verb_fn):
    return [_scan_finding(wcli, root, s, verb_fn=verb_fn)
            for s, _rid, _fkey in sites]


def _scan_suppressed(res):
    """Per-class suppressed non-product site totals ({} when none)."""
    suppressed = res.get("suppressed") or {}
    return {cls: bucket["sites"] for cls, bucket in sorted(suppressed.items())}


@mcp.tool()
def writ_explain_receipt(receipt_id: str) -> str:
    """Fetch a receipt and explain it in plain language.

    Use this to understand why a writ_check returned ALLOW, DENY, STEP_UP, or
    REVOKED. Returns the receipt with a human-readable breakdown.
    """
    try:
        return _fmt(_key_call("GET", "/v1/receipts/" + urllib.parse.quote(receipt_id, safe="")))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_tenant_notify(step_up_email: bool = None, step_up_webhook_url: str = "",
                       step_up_webhook_type: str = "") -> str:
    """Get or update step-up notification settings.

    With no arguments, returns the current settings. With arguments, updates
    them: step_up_email enables/disables step-up emails; step_up_webhook_url
    sets a generic or Slack webhook URL; use an empty string to clear.
    """
    try:
        body = {}
        if step_up_email is not None:
            body["stepUpEmail"] = step_up_email
        if step_up_webhook_url:
            body["stepUpWebhookUrl"] = step_up_webhook_url
            body["stepUpWebhookType"] = step_up_webhook_type or "generic"
        if body:
            return _fmt(_key_call("POST", "/v1/tenant/notify", body))
        return _fmt(_key_call("GET", "/v1/tenant/notify"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_principals() -> str:
    """List the tenant's principals (identity directory)."""
    try:
        return _fmt(_key_call("GET", "/v1/principals"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_verbs() -> str:
    """List the tenant's verb vocabulary, including custom verbs."""
    try:
        return _fmt(_key_call("GET", "/v1/verbs"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_keys() -> str:
    """List API key metadata for the tenant (never raw keys)."""
    try:
        return _fmt(_key_call("GET", "/v1/keys"))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_badge_token(label: str = "") -> str:
    """Mint a public badge token for the tenant and return its embed snippet.

    The badge renders the tenant's live gated-write count over the trailing
    30 days. The token is shown exactly once: store it, it is needed to
    revoke the badge. It is public by design (it lives in a README image
    URL) and cannot be used as an API key. See
    https://docs.withwrit.com/readme-badge for the verification model.

    Args:
        label: Optional private label for your own bookkeeping (max 40
            chars, letters/digits/space/_/.-). Never rendered on the badge.

    Returns the gate payload verbatim: badgeToken (writ_badge_...),
    badgeUrl, markdown (ready-to-paste README snippet), label, and a note.
    """
    try:
        body = {"label": label} if label else None
        return _fmt(_key_call("POST", "/v1/badge/tokens", body))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_badge_revoke(badge_token: str) -> str:
    """Revoke one of the tenant's badge tokens.

    Its badge image URL 404s from that moment on, so embeds show a broken
    image rather than a stale claim. Only tokens belonging to the caller's
    tenant can be revoked.

    Args:
        badge_token: The writ_badge_ token to revoke (shown once at mint time).
    """
    try:
        return _fmt(_key_call("POST", "/v1/badge/tokens/revoke",
                              {"badgeToken": badge_token}))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})

@mcp.tool()
def writ_tenant_invite() -> str:
    """Mint a team invite code (writ_inv_...) for your tenant.

    Share the code with teammates: they pass it as invite_code to
    writ_join_tenant (POST /v1/keys) to join this tenant instead of creating
    their own. Creating a new code ROTATES and invalidates the old one,
    so there is only ever one live invite code per tenant, and only mint when
    the team needs a fresh code.

    Returns the gate payload verbatim: inviteCode, tenantId, and a note.
    """
    try:
        return _fmt(_key_call("POST", "/v1/tenant/invites", None))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


@mcp.tool()
def writ_join_tenant(email: str, invite_code: str, tenant_name: str = "") -> str:
    """Join an existing Writ tenant with a team invite code. No API key needed.

    This is the join flow: the endpoint is unauthenticated (the caller has no
    key yet, that is the point) and issues a fresh API key on the invited
    tenant instead of creating a new one. This tool is not general key
    issuance: invite_code is required.

    Args:
        email:       Contact email for the new key.
        invite_code: The team's live writ_inv_... code (from
                     writ_tenant_invite, shared by a teammate).
        tenant_name: Optional display name; only sent when non-empty.

    Returns the gate payload verbatim: apiKey, tenantId, plan,
    monthlyChecks, defaultPolicy, and sponsorToken only when present.
    Store the apiKey immediately: it is shown once. Joining members receive
    NO sponsor token; only the first key of a brand-new tenant does. If a
    sponsorToken IS present, store it too: it is never recoverable and it
    approves grants and operates the kill switch. The gate rate-limits key
    issuance to 10 keys per hour per client IP.
    """
    try:
        body = {"email": email, "inviteCode": invite_code}
        if tenant_name:
            body["tenantName"] = tenant_name
        return _fmt(_call("POST", "/v1/keys", body))
    except WritError as e:
        return _fmt({"error": str(e), "status": e.status, "detail": e.payload})


def main():
    """Console-script entry point: run the MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
