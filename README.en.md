# Personal Ontology

Personal Ontology is a local-first toolkit. It reads Gmail read-only and a local WeChat CLI, proposes people, organizations, events, and relations, and keeps uncertain identity merges and key relationships out of the graph until you confirm them. It then serves the confirmed graph over MCP on `127.0.0.1`, and prints an import address you can paste into Cursor, Claude Desktop, or Codex.

The worked example is the fictional Marlow household of Cinder Wharf. It is not a real family, school, studio, or mailbox. The Chinese guide is [README.md](README.md).

## Five minutes, no accounts

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
ontology serve --example
```

In another terminal, `ontology connect --example` prints:

```text
http://127.0.0.1:8371/mcp
```

Paste that URL into Cursor's MCP settings, or save the JSON it prints into `~/.cursor/mcp.json`. Leave the server running. Ask: "What would be a good gift for Tansy Marlow, and how do you know?"

The confirmed answer is that she is 8, likes tin whistles, river stones, and illustrated star maps, and attends Cinder Wharf Conservatory. The evidence locator is on `gmail:message/msg-gifts`. Brass Lantern Studio and the chat contact "Tansy M." stay pending, so they must not be stated as facts.

`ontology serve --example --self-check` runs that question without staying up.

## Your own data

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

State lives in `~/.personal-ontology/` (`--home` or `ONTOLOGY_HOME`). Do not commit it.

Gmail uses a Desktop OAuth client that you create in your own Google Cloud project. This package ships no client secret. The only scope is `https://www.googleapis.com/auth/gmail.readonly`. The client downloads headers and snippets (`format=metadata`), and the code has no send, modify, or delete call.

WeChat is whatever `wechat-cli` is already on your `PATH` (`WECHAT_CLI` overrides the path). The tool runs `sessions` and `history` only. It never reads or writes `all_keys.json` and it never runs `wechat-cli init` for you. If the CLI is missing or not logged in, `ontology auth wechat` prints the install and login steps.

## What is confirmed immediately

Observed identities are facts: a From/To header, a chat sender, and the bare fact that those people corresponded or spoke in a chat.

These stay pending until `ontology confirm`:

- identity merges (overlapping names that are not the same string)
- key relations: parent, spouse, school, employer, membership, event attendance
- inferred attributes: interests, age, birthday

`ontology reject` remembers the rejection so a refresh does not raise the same guess. `ontology reopen` undoes that.

Extraction is local and heuristic. It misses a lot. That is preferable to writing a joke into the graph. Spoken preferences that those rules miss go through the [deep-dive playbook](skills/personal-ontology/deep-dive-playbook.md): cap sessions by recency, redact locally, then synthesize one-sentence pending items.

## Privacy

No telemetry. Tokens stay in the data directory with mode `0600`. MCP binds `127.0.0.1` only. `0.0.0.0`, `::`, and other interfaces are refused. `--allow-remote` may name one specific interface and still refuses wildcards. There is no authentication on the port, so do not publish it. `.gitignore` covers `.env`, databases, token files, client secrets, and `all_keys.json`.

Evidence snippets are returned to your own local agent so it can answer "how did you know?". Do not paste the mailbox into a hosted chat.

## Clients

Cursor and Codex use the HTTP URL above. Codex's `~/.codex/config.toml`:

```toml
[mcp_servers.personal-ontology]
url = "http://127.0.0.1:8371/mcp"
```

Claude Desktop usually wants stdio. `ontology connect --stdio` prints a `command` / `args` block that runs `ontology serve --stdio`.

ChatGPT on the web, the mobile apps, and custom GPTs cannot reach `127.0.0.1`. A custom GPT can only call a public HTTPS action. Exposing this graph to make that work uploads your personal data. If the ChatGPT desktop app on your machine has no local MCP connector, it cannot use this server. Ask in Cursor, Claude Desktop, or Codex instead.

## Evidence and refresh

`get_evidence` returns confirmed pointers only: `source`, `locator`, `snippet`, and what the snippet supports. Pending evidence is visible in `ontology review` and is not served as a fact.

`get_brief` is the gift-question tool. `search_entities`, `get_entity`, `get_relations`, and `list_events` are the rest. If a name matches more than one confirmed person, the tool stops and does not apply a pending merge.

Run `ontology extract` again to refresh. Locators dedupe messages. Confirmed facts remain. `serve --example` rebuilds a separate `example.db` and does not touch `graph.db`. Practice confirmations in a scratch home:

```bash
ontology --home /tmp/ontology-practice extract --source example
ontology --home /tmp/ontology-practice review
```

## Tests

Python 3.11+. `pip install -e ".[dev]"`, then `pytest`. The suite proves `serve --example`, confirmation gating, the bind-address guard, and evidence on the sample gift question, including a real loopback MCP call.

The agent skill is [skills/personal-ontology/SKILL.md](skills/personal-ontology/SKILL.md). High-recall, low-token chat extraction, including WeChat / `wechat-cli` pitfalls, is [skills/personal-ontology/deep-dive-playbook.md](skills/personal-ontology/deep-dive-playbook.md).
