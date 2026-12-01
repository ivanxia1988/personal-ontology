---
name: personal-ontology
description: >-
  Run the local-first personal ontology end to end: init, read-only Gmail and
  wechat-cli auth, extract, review, confirm, serve a loopback MCP, and print
  the Cursor import address. Use when the user wants a personal graph, to
  import mail or WeChat (个人本体、邮箱、微信), to confirm an identity merge or a
  family/school/employer link, to deep-dive local chat for spoken preferences
  without dumping raw history into the model, or to answer a personal question
  such as a gift from confirmed evidence and show how you know.
---

# Personal Ontology

The command is `ontology` (or `python -m personal_ontology`). Data stays in `~/.personal-ontology` unless `--home` or `ONTOLOGY_HOME` is set. Speak to the user in their language. Default to 简体中文 when they write in Chinese.

## Install

`ontology install-skill` copies this directory (`SKILL.md` plus [deep-dive-playbook.md](deep-dive-playbook.md)) into the agent skill folder. Both files stay together. The one-line installer and the manual copy live in the repository `README.md` and `README.en.md`.

```bash
ontology install-skill
ontology install-skill --agent all
ontology install-skill --scope project
```

`--agent` defaults to `auto`: every detected directory among `~/.claude`, `~/.codex`, and `~/.cursor`. It does not create a config directory that is not there yet. `--agent all` writes all three. `--scope project` writes under the current directory, or `--project-dir`.

| Agent | Global | Project |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/personal-ontology/` | `.claude/skills/personal-ontology/` |
| Codex | `~/.codex/skills/personal-ontology/` | `.agents/skills/personal-ontology/` |
| Cursor | `~/.cursor/skills/personal-ontology/` | `.cursor/skills/personal-ontology/` |

A user can start with: "Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it." Installing the skill does not start the graph. Answers about a person still require `ontology serve` on `127.0.0.1`.

## Do not cross these lines

- Do not `confirm` an identity merge or a key relation (parent, spouse, school, employer, membership, event) unless the user has explicitly accepted that proposal id in this conversation. Showing them the snippet and waiting is the step. "Looks right" from you is not a yes.
- Do not `confirm` a batch. One id at a time, after they say yes to that one.
- Do not open, copy, print, or pass `all_keys.json`. Do not run `wechat-cli init`. If WeChat is not ready, show the install and login text from `ontology auth wechat` and stop.
- Do not send mailbox bodies, chat logs, tokens, or the OAuth client JSON to a hosted chat, a custom GPT, or any host that is not the user's own machine. The local MCP client is the intended reader.
- Do not bind outside `127.0.0.1`. Never pass `--host 0.0.0.0` or `--allow-remote` unless the user typed that request and understands the port has no authentication.
- Do not invent relatives, employers, schools, or interests that `get_brief` / `get_evidence` did not return. Pending rows are not facts. Similar names are not the same person until a merge is confirmed.
- Do not dump raw chat history into a model. Do not copy wxids, verification codes, payment amounts, or medical text into a review item, the graph, or a commit. Deep extraction is the funnel in [deep-dive-playbook.md](deep-dive-playbook.md).
- Do not treat a nickname, a form of address, or a group title as a confirmed legal name, kinship, or job title.
- Do not commit `.personal-ontology/`, `gmail_token.json`, client secrets, `.env`, or `*.db`.

## Order of work

1. No mailbox yet: `ontology serve --example`, then `ontology connect --example`. Ask about Tansy Marlow and call `get_evidence`.
2. Real data: `init`, then `auth`, then `extract`, then `review`. Confirm one id at a time. Then `serve` and `connect`.
3. Spoken preferences the rules missed: the L0–L3 funnel below. Output stays pending.
4. A question about a person: `get_brief`, then `get_evidence`. Pending rows are not facts.

## Five-minute path, no accounts

Use this when the user wants to see the loop before connecting a mailbox.

```bash
ontology serve --example
ontology connect --example
```

Leave `serve` running. The import address is `http://127.0.0.1:8371/mcp`. Paste it into Cursor MCP settings, or paste the JSON from `connect` into `~/.cursor/mcp.json`.

The example is the fictional Marlow household of Cinder Wharf. A fair question is what gift Tansy Marlow would like. Then call `get_evidence` before answering "how did you know?". Brass Lantern Studio and "Tansy M." are pending on purpose. Do not state them as facts.

`ontology serve --example --self-check` checks the same question without staying up. It does not touch the user's `graph.db`.

To practice confirm on the fiction, use a scratch home. Never run `--source example` against the default home if real mail is already there.

```bash
ontology --home /tmp/ontology-practice init
ontology --home /tmp/ontology-practice extract --source example
ontology --home /tmp/ontology-practice review
```

## Real data

1. `ontology init`
2. Gmail. The user creates a Desktop OAuth client in their own Google Cloud project and downloads the JSON. You do not supply a client secret. Scope is only `https://www.googleapis.com/auth/gmail.readonly`.

   ```bash
   ontology auth gmail --client /absolute/path/to/desktop-client.json
   ```

   The file must contain an `installed` client. If it sits inside a git repo, warn them and do not commit it. This step needs a browser.

3. WeChat.

   ```bash
   ontology auth wechat
   ```

   Success means the local `wechat-cli` can list sessions. Failure prints what to install and that they must run `wechat-cli init` themselves while WeChat is logged in.

4. `ontology extract` (or `--source gmail` / `--source wechat`). This is also the refresh command. It is idempotent. New guesses become new pending proposals. Rejected ones stay rejected.

5. `ontology review` for the user, `ontology review --json` for you. Read each pending item's `reason`, `locator`, and `snippet` aloud. Group them, but ask for a decision per id. Map their yes/no to `ontology confirm <id>` or `ontology reject <id>`. `ontology reopen <id>` only after they say a rejection was a mistake.

6. `ontology serve`, then `ontology connect`. Give them the import address and the config block. Tell them the server process has to stay up.

Observed facts enter the graph without a proposal: email headers, chat senders, and the fact of a correspondence. Family, school, employer, interests, age, birthday, events, and merges do not.

## Deep extraction

Local rules miss spoken preferences and everyday trade-offs ("I'm lukewarm on this", "don't buy that", "better to take piano than X"). Pasting tens of thousands of raw messages into a model wastes tokens and leaks amounts, medical details, and verification codes. When the user wants that recall from WeChat or another local chat, run the four-tier funnel. The fictional Marlow dinner (before/after, raw noise, the pending row, the household graph) is [deep-dive-playbook.md](deep-dive-playbook.md#marlow-walkthrough). Rationale, compression benchmarks, and the diagnostics are in that same file.

The funnel emits pending review items only. It does not relax the confirmation gate, and it does not write `graph.db`.

### L0 — Recency-capped session profiling

Sessions arrive ordered by recent activity. Classify each as 1:1, small group, large group, or official account / notification / collapsed group. Run per-session `stats` only on the top ~150–250 recently active candidates, plus must-check family and school chats. Serial `stats` costs about 9–10 seconds per session and stalls past 50 minutes on a cold tail. Leave that tail unstated and start L1 on the hot set. Do not block on 400+ cold chats.

### L1 — Denoise, redact, and bucket locally

Token savings happen here, in a local script, before any model call.

- Drop "ok", "received", stickers, `[image]` / `[voice]`, raw link and mini-program cards, and voice-message XML.
- Rank `me` attitude and decision lines first ("prefer", "lukewarm on", "don't buy", "next time never", "better than"). They are much denser than inbound chatter or group announcements. Signal order: the user's own messages, then the other person in a 1:1, then announcements.
- Bucket the keepers: food and shopping habits, children's interests / activities / gift clues, household and travel plans, personal tools / work / learning, and the top 1:1 contacts. Cap snippets per session per bucket.
- Before L2, redact phone numbers, ID numbers, card numbers, verification codes, payment amounts, exact street and unit numbers, and student IDs. Drop medical, dental, and clinical content entirely. Also drop tickers, positions, and leftover XML in this step.
- Log raw versus L2-bound messages, characters, and estimated tokens. Field benchmark: about 30× fewer tokens and about 50× fewer characters overall, and about 100×–150× on one high-volume spouse 1:1 thread. Absolute counts from a real export stay on the machine.

### L2 — One redacted sentence, still pending

Each item is `date (local timezone) + chat name + one-sentence redacted summary + confidence + pending`.

Reproduce no raw transcript. Invent no legal name from a nickname, remark, or wxid. Instantiate no large-group member list as colleagues or relatives. Confidence does not clear `pending`.

### L3 — The same confirm gate

`ontology confirm <id>` only after the user accepts that id, one at a time. A rejected proposal stays suppressed on later refreshes. A deep-dive sentence with no proposal id remains a review line. Leave `graph.db` untouched.

### Priors, before you read a body

- Remarks and aliases outlast nicknames. Write no raw wxid into an artifact.
- The session title is a routing prior: 1v1 lesson group, child's class group, alumni group, neighborhood group-buy. A title is not a confirmed school, employer, or membership.
- "X's mom", "brother-in-law", and "Boss X" can support a pending proposal. They are not a confirmed relation or job title.
- For family and teachers, use a 12-month window and keep the all-time count. A parent can have 0 messages in the last 6 months and hundreds in months 6–12.
- A large group (hundreds of members) is high volume and low personal-graph signal. Keep it with a member-count cap, a title prior, or a whitelist. Skip naive top-N by volume.

### If WeChat looks empty or newer than it is

- `history --json` may return `messages` as strings, `[YYYY-MM-DD HH:MM] sender: content`, with `me` for the account owner. A dict-only parser exits 0 and reports 0 messages. Parse the strings. The built-in adapter ignores non-dict messages, so an empty WeChat extract plus a non-empty session list means you inspect the JSON shape before calling the chat empty.
- Put two clocks at the top of the review report: the session list's last-active time, and the oldest and newest timestamp `history` or `search` actually returned. Local DB sync lag can leave the readable window months behind the session row. State that gap. The recent months were not read unless those timestamps say so.
- Emoji, other special characters, a changed remark, or a collapsed group folder can appear in `sessions` and still fail lookup by display name. Try an alias, then mark the chat unreadable. The report carries the display name and the failure, and no wxid.
- "eat", "buy", and "take" also match medical text, payment amounts, and tickers or positions. Voice payloads may be raw XML. Filter those in L1.

## Answering from the graph

Use the MCP tools, in this order when the question is about a person:

1. `get_brief` with the name or id. If it returns `ambiguous`, list the candidates and stop. Do not merge them yourself.
2. `get_evidence` with the entity id, and again with any relation id you are about to rely on.
3. Answer only from those payloads. Quote the snippet and name the locator (`gmail:message/...` or `wechat:<chat>/<id>`).
4. If the useful fact is missing, say it is not in the confirmed graph and offer `ontology review`. Do not fish pending evidence out through MCP. `get_evidence` returns `not_confirmed` for that on purpose.

Tools: `search_entities`, `get_entity`, `get_relations`, `get_brief`, `list_events`, `get_evidence`.

## Clients that are not Cursor

- Claude Desktop: `ontology connect --stdio`, command `ontology` with args `serve --stdio`.
- Codex: the `~/.codex/config.toml` block from `ontology connect`.
- ChatGPT on the web, mobile, and custom GPTs cannot call `127.0.0.1`. Say so. Do not suggest port-forwarding or a public HTTPS wrapper.

## When something fails

- `ontology auth wechat` exits 2: repeat its message. Do not go looking for key files under `~/.wechat-cli` or `~/.wx-cli`.
- Gmail client JSON is rejected: it is not a Desktop client. Do not print the file.
- `serve` without a graph: they still need `extract`, or they can use `--example`.
- Bind error mentioning `0.0.0.0`: the guard worked. Keep the default host.
- WeChat extract reports 0 messages while `sessions` is non-empty, or the session looks newer than any line you can read: string-shaped `history --json`, or a visibility window behind the session timestamp. Follow [deep-dive-playbook.md](deep-dive-playbook.md). Leave the gap empty.
