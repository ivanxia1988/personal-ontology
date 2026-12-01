# Personal Ontology

A local-first personal graph. It reads Gmail read-only and a local WeChat CLI, and it keeps uncertain identity merges and key relationships (family, school, employer) out of the graph until you confirm them. Confirmed facts are served over MCP on `127.0.0.1` to Cursor, Claude Desktop, or Codex. An answer to "how did you know?" has to carry an evidence pointer.

The worked example is the fictional Marlow household of Cinder Wharf. It is not a real family, school, studio, or mailbox. The Chinese guide is [README.md](README.md).

## See it in action

The question:

> Plan a weekend dinner with the family, and a gift for Tansy.

**Without a personal ontology**, the reply is a generic web-style suggestion:

> Book a highly rated clam-chowder place on the harbor, and buy a building set kids that age usually like.

**With the confirmed example graph** (`ontology serve --example`, only what the fictional user already accepted):

> Tansy Marlow is 8, birthday 14 March, daughter of Nia Marlow and Ellis Marlow. She attends Cinder Wharf Conservatory and is going to Star-map night on 18 April. Confirmed likes: tin whistles, river stones, illustrated star maps. Pick the gift from those. Evidence: `gmail:message/msg-gifts`. There is no confirmed restaurant preference. Brass Lantern Studio and the chat display name "Tansy M." are still pending, so they are not in this answer.

**After you confirm the one deep-dive row below**, the same question picks up an explicit veto:

> Skip the clam-chowder place; Ellis said it was too salty. The harbor sushi spot was the one he preferred. The gift is still a tin whistle or an illustrated star map.

That veto is not in the example server until you accept that row. The full walkthrough is in the [deep-dive playbook](skills/personal-ontology/deep-dive-playbook.md#marlow-walkthrough).

### Funnel snapshot (fictional Marlow thread)

Fiction: the WeChat account is Ellis's, and the chat is his 1:1 with Nia. These five lines show the shape. They are not an export, and they are not real restaurants.

| Raw line | L1 |
| --- | --- |
| `Nia Marlow: ok` | Drop |
| `me: [Sticker]` | Drop |
| `me: <msg><voicemsg length="3"/></msg>` | Drop (voice XML) |
| `Nia Marlow: paid 48` | Drop (amount) |
| `me: Skip the clam chowder place next time, too salty — the harbor sushi spot was much better` | Keep. This is the account owner's attitude line |

L2 emits one pending row:

| Date (local tz) | Chat | One-sentence redacted summary | Confidence | Status |
| --- | --- | --- | --- | --- |
| 2026-03-08 | Nia Marlow (1:1) | Ellis would skip the salty clam-chowder place next time and preferred the harbor sushi spot. | high | pending |

Confirmed household slice (the example graph; pending items are not drawn):

```mermaid
flowchart LR
  Nia[Nia Marlow] ---|spouse| Ellis[Ellis Marlow]
  Nia ---|parent| Tansy[Tansy Marlow]
  Ellis ---|parent| Tansy
  Tansy ---|attends| School[Cinder Wharf Conservatory]
  Tansy ---|event| Night[Star-map night]
```

Also confirmed for Tansy: age 8, birthday 14 March, tin whistles, river stones, illustrated star maps. Still pending: Brass Lantern Studio, the display name "Tansy M.", and the restaurant veto above.

Field benchmark for a real export, not for this five-line toy: about 30× fewer tokens and 50× fewer characters overall, and about 100×–150× on one high-volume spouse 1:1. Those absolute counts stay on your machine.

## One-Command Install & Use

### Step 1 — One command installs both CLI and Agent Skill

**Option A (one line)**

```bash
curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | bash
```

`ONTOLOGY_AGENT` defaults to `auto`: install only into `~/.claude`, `~/.codex`, and `~/.cursor` that already exist. To write all three, including on a machine that has none of those directories yet:

```bash
curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | ONTOLOGY_AGENT=all bash
```

Python 3.11 or newer is required. `install.sh` uses `uv tool install` when `uv` is already installed, then `pipx`, then `python3 -m pip install --user` only when `python3` itself is 3.11 or newer. If `python3` is older (stock macOS Command Line Tools ships 3.9.6, and pip 21.2 ignores `requires-python`, which installs an empty package and no `ontology` command), the script installs `uv` with the official installer (`https://astral.sh/uv/install.sh`) and then runs `uv tool install`. Set `ONTOLOGY_NO_AUTO_UV=1` to refuse that automatic install and exit instead of falling through to old pip. After install, the script checks that `ontology` exists and `ontology --version` succeeds. If `~/.local/bin` is not on the login shell `PATH`, the script prints a one-line command that appends it to `~/.zshrc` or `~/.bashrc`.

**Option B (uv directly, two lines)**

```bash
uv tool install git+https://github.com/ivanxia1988/personal-ontology.git
ontology install-skill --agent all
```

### Step 2 — Try in 10 seconds, or connect your own data

Zero-config demo (the fictional Marlow household, no accounts):

```bash
ontology serve --example
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8371/health
ontology connect
```

`GET /` and `GET /health` both return HTTP 200 JSON: `status` is `ok`, `version` is the package version, `mode` is `example` (or `personal` for your own graph), and `mcp_url` is the MCP address. Opening `/mcp` in a browser hangs on SSE; use `/` or `/health` for a health check.

`ontology serve --example` stores the example database in a cache directory (`$XDG_CACHE_HOME/personal-ontology/example`, or `~/.cache/personal-ontology/example`). It does not create `~/.personal-ontology/` and does not write an empty `config.json` there. Pass an explicit directory with `ontology --home DIR serve --example` when you want one.

Leave `serve` running. HTTP MCP works only while `ontology serve` (or `ontology serve --example`) stays up. `ontology connect` prints MCP config you can paste into Claude Code, Codex, or Cursor, and it tells you to append that snippet to an existing `~/.codex/config.toml`, `~/.cursor/mcp.json`, or `.cursor/mcp.json` instead of overwriting the file. The import address is `http://127.0.0.1:8371/mcp`. Ask what gift Tansy Marlow would like, and how you know. The confirmed answer uses tin whistles, river stones, illustrated star maps, age 8, and Cinder Wharf Conservatory. Brass Lantern Studio and "Tansy M." stay pending.

`ontology serve --example --self-check` runs that question without staying up. Exit 0 and a `tin whistle` snippet means the example graph is fine.

Your own data:

```bash
ontology init
ontology auth gmail --client ~/secrets/gmail-desktop.json
ontology auth wechat
ontology extract
ontology review
```

Gmail client setup and the WeChat CLI are under "Your own data" below.

### Step 3 — Use it in Claude Code, Codex, or Cursor with one sentence

> 使用 personal-ontology 技能，从我的 Gmail / 微信抽出一份草稿，让我逐条确认。

> Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it.

The skill teaches the procedure. It does not open the graph. The graph still needs `ontology serve`. The agent must not confirm an identity merge or a key relation on its own, and it must not open `all_keys.json`.

<details>
<summary>手动安装 / Manual install from source</summary>

Python 3.11 or newer is required. On a Mac with only Command Line Tools, `python3` is often 3.9 and old pip ignores `requires-python`. Use `install.sh` above (it installs `uv` when needed; `ONTOLOGY_NO_AUTO_UV=1` refuses and exits) or install Python 3.11+ first.

Clone once:

```bash
git clone https://github.com/ivanxia1988/personal-ontology.git ~/src/personal-ontology
cd ~/src/personal-ontology
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
ontology install-skill --agent auto
```

To skip the CLI, link the skill directory. `SRC` needs both `SKILL.md` and `deep-dive-playbook.md`. `ln -sfn` tracks the clone; for a frozen copy, replace `ln -sfn "$SRC"` with `cp -R "$SRC"`. Run the project-level lines from that project's root.

```bash
SRC=~/src/personal-ontology/skills/personal-ontology
mkdir -p ~/.claude/skills && ln -sfn "$SRC" ~/.claude/skills/personal-ontology
mkdir -p .claude/skills && ln -sfn "$SRC" .claude/skills/personal-ontology
mkdir -p ~/.codex/skills && ln -sfn "$SRC" ~/.codex/skills/personal-ontology
mkdir -p .agents/skills && ln -sfn "$SRC" .agents/skills/personal-ontology
mkdir -p ~/.cursor/skills && ln -sfn "$SRC" ~/.cursor/skills/personal-ontology
mkdir -p .cursor/skills && ln -sfn "$SRC" .cursor/skills/personal-ontology
```

| Agent | Global | Project |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/personal-ontology/` | `.claude/skills/personal-ontology/` |
| Codex | `~/.codex/skills/personal-ontology/` | `.agents/skills/personal-ontology/` |
| Cursor | `~/.cursor/skills/personal-ontology/` | `.cursor/skills/personal-ontology/` |

The procedure is [skills/personal-ontology/SKILL.md](skills/personal-ontology/SKILL.md). High-recall chat extraction is [skills/personal-ontology/deep-dive-playbook.md](skills/personal-ontology/deep-dive-playbook.md).

</details>

## Your own data

State lives in `~/.personal-ontology/` (`--home` or `ONTOLOGY_HOME`). Do not commit it.

```bash
ontology init
ontology auth gmail --client ~/secrets/gmail-desktop.json
ontology auth wechat
ontology extract
ontology review
ontology confirm prp_...
ontology serve
ontology connect
```

Gmail uses a Desktop OAuth client you create in your own Google Cloud project. This package ships no client secret. The only scope is `https://www.googleapis.com/auth/gmail.readonly`. If the consent screen offers send, modify, or delete, stop. The client downloads headers and snippets (`format=metadata`). The token file is `gmail_token.json` with mode `0600`. Do not paste the client JSON or the token into chat.

WeChat is whatever `wechat-cli` is on your `PATH` (`WECHAT_CLI` overrides it). The tool runs `sessions` and `history` only. It never reads or writes `all_keys.json` and it never runs `wechat-cli init` for you. If the CLI is missing or not logged in, `ontology auth wechat` prints the install and login steps.

`extract` skips a source that is not authorized. `review` is for you; `review --json` is for the agent. Confirm one id at a time. `ontology reject` remembers the rejection. `ontology reopen` undoes a mistaken rejection.

Spoken preferences ("skip that place next time") often miss the local rules. The [deep-dive playbook](skills/personal-ontology/deep-dive-playbook.md) is the extra pass: cap sessions by recency, redact locally, synthesize one-sentence pending items.

## What is confirmed immediately

Observed identities are facts: a From/To header, a chat display name, and the bare fact that those people corresponded or spoke in a chat.

These stay pending until `ontology confirm`, and MCP does not serve them:

| Kind | Example |
| --- | --- |
| Identity merge | Overlapping names that are not the same string, such as `Tansy` and `Tansy Marlow` |
| Key relation | Parent, spouse, school, employer, membership, event attendance |
| Inferred attribute | Interests, age, birthday |
| A name that was only mentioned | No standalone identity yet |

Extraction is local and heuristic. It misses a lot. That is preferable to writing a joke into the graph.

## Privacy

No telemetry. Tokens stay in the data directory with mode `0600`. MCP binds `127.0.0.1` only. `0.0.0.0`, `::`, and other interfaces are refused. `--allow-remote` may name one specific interface and still refuses wildcards. There is no authentication on the port, so do not publish it. `.gitignore` covers `.env`, databases, token files, client secrets, and `all_keys.json`.

Evidence snippets go to your own local agent so it can answer "how did you know?". Do not paste the mailbox into a hosted chat.

## Connect the graph

This is the MCP server, separate from the skill directory above. `ontology serve` and `ontology connect` print the address. Keep `ontology serve` or `ontology serve --example` running for HTTP; when the process stops, the address has no graph.

Check that it is listening:

```bash
curl -fsS http://127.0.0.1:8371/health
```

`/` and `/health` return `status`, `version`, `mode` (`example` or `personal`), and `mcp_url`. Append the snippets below to an existing file. Do not overwrite `~/.codex/config.toml`, `~/.cursor/mcp.json`, or `.cursor/mcp.json`.

Cursor uses HTTP:

```json
{
  "mcpServers": {
    "personal-ontology": {
      "url": "http://127.0.0.1:8371/mcp"
    }
  }
}
```

Claude Code uses HTTP. Append this to `~/.claude.json` or a project `.mcp.json`:

```json
{
  "mcpServers": {
    "personal-ontology": {
      "type": "http",
      "url": "http://127.0.0.1:8371/mcp"
    }
  }
}
```

Claude Desktop usually wants stdio. `ontology connect --stdio` prints a `command` / `args` block that runs `ontology serve --stdio`.

Codex — append these lines to `~/.codex/config.toml` (do not overwrite the file):

```toml
[mcp_servers.personal-ontology]
url = "http://127.0.0.1:8371/mcp"
```

ChatGPT on the web, the mobile apps, and custom GPTs cannot reach `127.0.0.1`. A custom GPT can only call a public HTTPS action. Exposing this graph to make that work uploads your personal data. If the ChatGPT desktop app on your machine has no local MCP connector, it cannot use this server. Ask in Cursor, Claude Desktop, or Codex instead.

## Evidence and refresh

`get_evidence` returns confirmed pointers only: `source`, `locator`, `snippet`, and what the snippet supports. Pending evidence is visible in `ontology review` and is not served as a fact.

`get_brief` is the gift-question tool. `search_entities`, `get_entity`, `get_relations`, and `list_events` are the rest. If a name matches more than one confirmed person, the tool stops and does not apply a pending merge.

Run `ontology extract` again to refresh. Locators dedupe messages. Confirmed facts remain. `serve --example` rebuilds `example.db` in the cache directory. It does not write `~/.personal-ontology/graph.db` and does not drop an empty `config.json` there. Practice confirmations in a scratch home:

```bash
ontology --home /tmp/ontology-practice init
ontology --home /tmp/ontology-practice extract --source example
ontology --home /tmp/ontology-practice review
```

Do not run `--source example` against the default home if real mail is already there.

## Tests

Python 3.11+. `pip install -e ".[dev]"`, then `pytest`. The suite proves `serve --example`, confirmation gating, the bind-address guard, and evidence on the sample gift question, including a real loopback MCP call.
