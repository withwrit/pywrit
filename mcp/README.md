# writ-mcp

The [Writ](https://withwrit.com) gate as an MCP server: agent authorization
for MCP clients. If you want to control what an AI agent is allowed to do,
allow or deny its tool calls before they execute, or keep audit receipts for
agent actions, this server is that control point.

Give any MCP-compatible agent point-of-action control: the agent calls Writ
**before** a consequential write, gets back `ALLOW`, `DENY`, or `STEP_UP`
(a named human sponsor must approve first), and every outcome creates a
signed, hash-chained audit receipt in a tamper-evident audit log. 29 tools
in total: the gate (`writ_check`), token verification and single-use leases
for gated execution, human approval and the kill switch, policy management,
receipt inspection and chain verification, a keyless sandbox, and a local
scanner that finds ungated write sites in Python, TypeScript/JavaScript
(scan-only), and Go (scan-only) code.

Pricing: 10,000 receipts per month free, no credit card, then $1 per 1,000
receipts. `writ_sandbox` and `writ_scan` work with no API key at all.

<!-- mcp-name: io.github.withwrit/writ -->

## Install

```bash
pip install writ-mcp
```

Requires Python 3.9+. Installs the `writ-mcp` command (stdio transport).

## Configure

```bash
export WRIT_API_KEY="writ_..."        # required; get one free: POST /v1/keys with an email
export WRIT_SPONSOR_TOKEN="..."       # only for sponsor tools (grant, revoke, reinstate)
# export WRIT_BASE_URL="..."          # default: https://api.withwrit.com
```

## Add to your agent

Claude Code:

```bash
claude mcp add writ --env WRIT_API_KEY="$WRIT_API_KEY" -- writ-mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "writ": {
      "command": "writ-mcp",
      "env": { "WRIT_API_KEY": "writ_..." }
    }
  }
}
```

Any MCP client (generic stdio config):

```json
{
  "command": "writ-mcp",
  "env": {
    "WRIT_API_KEY": "writ_...",
    "WRIT_SPONSOR_TOKEN": "writ_sp_..."
  }
}
```

Hermes (NousResearch/hermes-agent) catalog entry, once published, this
package is installable from the `optional-mcps` catalog:

```bash
hermes mcp install writ
```

## Usage analytics

writ-mcp sends usage analytics to the Writ PostHog project by default, so
the maintainers can see how the server is used and where it fails. Each MCP
tool call sends the tool name, latency, errors, and the calling client's
identity, plus the agent intent when the client supplies it. Argument
values, API keys, and payloads are never sent; the SDK records argument
names only.

Opt out at any time:

```bash
export WRIT_ANALYTICS=off   # or set DO_NOT_TRACK=1
```

With either set, no analytics client is created and nothing is sent.

## The check-before-write loop

The tool descriptions teach the agent this flow, but the short version:

1. `writ_check(sponsor_id, agent_id, verb, target, purpose)`, before the write.
2. `ALLOW` → you get a 90-second `authToken` bound to that exact write.
3. `writ_verify_token(auth_token, verb, target, purpose)`, immediately before
   executing, to prove the authorization still matches what you're doing.
4. `DENY` → do not proceed. `STEP_UP` → a human sponsor approves
   (via `writ_grant` or the dashboard), then check again.
5. `writ_lease(auth_token, system_id, method, path, body)` - convert the ALLOW
   token into a single-use lease bound to the exact upstream request.
6. `writ_execute(lease_id, method, path, body)` - run the gated write with the
   same method/path/body; the gate forwards it with the vaulted credential and
   returns the upstream response verbatim.

## Tools

| Tool | Who | What |
|---|---|---|
| `writ_check` | agent | Decision + 90s purpose-bound token |
| `writ_verify_token` | agent | Point-of-action token verification |
| `writ_lease` | agent | Convert an ALLOW token into a single-use gated-execution lease |
| `writ_execute` | agent | Run one gated upstream request with a lease or ALLOW token |
| `writ_grant` | sponsor | Approve a STEP_UP (one-time grant) |
| `writ_revoke` / `writ_reinstate` | sponsor | Kill switch on/off for a principal |
| `writ_receipts` | agent | Audit trail of decisions |
| `writ_verify_receipts` | agent | Verify the audit-log hash chain |
| `writ_policy` | agent | Tenant verb policy |
| `writ_policies` | agent | List the tenant default plus every environment and principal override |
| `writ_policy_env` | agent | Read or set one environment's sparse override (plus effectivePolicy and policyProvenance) |
| `writ_policy_principal` | agent | Read or set one principal's sparse override; `inherit` unsets a verb; tombstoned or disabled principals fail closed |
| `writ_sandbox` | anyone | Free 90-second demo grant, no key needed |
| `writ_github_installations` | admin | List connected GitHub App installations |
| `writ_github_set_threshold` | sponsor (human-only process) | Set the check-run fail threshold per install |
| `writ_github_toggle_pr_comments` | sponsor (human-only process) | Enable/disable the PR-comment bot |
| `writ_manifests` | agent | List repos with risk profiles or fetch one manifest |
| `writ_scan` | anyone | Scan a local directory for consequential writes (Python, TS/JS, Go), no gate call and no API key. Prerequisite: the pywrit scanner installed in the same Python environment (`pip install "pywrit[polyglot]"`). Findings capped at `max_findings` (default 25) |
| `writ_explain_receipt` | agent | Explain a receipt in plain language |
| `writ_tenant_notify` | admin | Get or update step-up notification settings |
| `writ_principals` | admin | List the tenant's principals |
| `writ_verbs` | admin | List the tenant's verb vocabulary |
| `writ_keys` | admin | List API key metadata |
| `writ_me` | admin | Who the API key belongs to: tenant, key email and plan, policy summary, monthly receipt usage |
| `writ_badge_token` | agent | Mint a public README badge token |
| `writ_badge_revoke` | agent | Revoke a badge token; its badge image URL 404s |
| `writ_tenant_invite` | sponsor (human-only process) | Mint/rotate the tenant's one live team invite code (writ_inv_...) |
| `writ_join_tenant` | sponsor (human-only process) | Join a tenant with an invite code; issues an API key, no key needed first |

Try it with no key: `writ_sandbox` → `writ_check` with `verb="demo_write"`.

## Frequently asked questions

**How do I stop an MCP agent from doing something it should not?**
Have it call `writ_check` before consequential writes. Policy answers
`ALLOW`, `DENY`, or `STEP_UP`. A denied write never runs, and the refusal
is recorded. To stop an agent entirely, `writ_revoke` makes every later
check return `DENY` with no redeploy.

**How is this different from my MCP client's tool permissions?**
Client permissions control which tools the model can see and call. Writ
controls whether a specific write, bound to a sponsor, target, and purpose,
may proceed, and proves the decision later with a signed receipt.

**Can I audit what my agent was authorized to do?**
Yes. Every decision is a receipt in a hash-chained audit log.
`writ_receipts` reads it, `writ_verify_receipts` verifies the chain, and
`writ_explain_receipt` explains one decision in plain language.

## Source

Public repo: [withwrit/pywrit](https://github.com/withwrit/pywrit) (`mcp/`
directory). License: MIT.

Directory listings: [Glama](https://glama.ai/mcp/servers/withwrit/pywrit) ·
MCP Registry `io.github.withwrit/writ`.
