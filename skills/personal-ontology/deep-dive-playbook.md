# Deep-dive playbook

Field notes for a high-recall pass over local chat, especially WeChat via `wechat-cli`. The operating contract is [SKILL.md](SKILL.md). Read that file first. This file is the Marlow walkthrough, the funnel, the compression numbers, and the CLI failure modes.

This repository is public. Examples are abstract ("spouse 1:1 chat", "child's class group", "alumni group") or they use the fictional Marlow household of Cinder Wharf. Real names, schools, employers, group titles, cities, brands, handles, and chat text do not belong here, in a commit, or in a hosted chat. Funnel counts from a real export stay on that machine.

`ontology extract` stays the default. It would rather miss a sentence than store a joke as fact. A deep dive is the extra pass for spoken preferences those rules skip. Every hit is still pending until the user accepts that one item.

## Marlow walkthrough

Fiction only. Cinder Wharf, the Marlows, the Conservatory, and Brass Lantern Studio are made up. The five chat lines below are not in `marlow.json` and they are not a real export. No real restaurant is named.

**Question.** "Plan a weekend dinner with the family, and a gift for Tansy."

**Before any graph.** A generic answer books a highly rated clam-chowder place and suggests a building set. It does not know who Tansy is.

**After the confirmed example graph** (`ontology serve --example`). The fictional user has already accepted these facts, and only these:

| Fact | Status in the example |
| --- | --- |
| Nia Marlow and Ellis Marlow are spouses | confirmed |
| Both are parents of Tansy Marlow | confirmed |
| Tansy is 8, birthday 14 March | confirmed |
| Likes tin whistles, river stones, illustrated star maps | confirmed, evidence `gmail:message/msg-gifts` |
| Attends Cinder Wharf Conservatory | confirmed |
| Going to Star-map night on 18 April | confirmed |
| Nia works at Brass Lantern Studio | pending |
| Display name "Tansy M." is the same person as Tansy Marlow | pending |

The reply uses the confirmed rows and stops:

> Tansy Marlow is 8, birthday 14 March, daughter of Nia and Ellis. She attends Cinder Wharf Conservatory and is going to Star-map night on 18 April. Gift: a tin whistle or an illustrated star map. Evidence: `gmail:message/msg-gifts`. No confirmed restaurant preference. Brass Lantern Studio and "Tansy M." stay out of the answer.

**The thread the keyword rules miss.** In this fiction the WeChat account is Ellis's, and the chat is his 1:1 with Nia. Local "likes / loves / 喜欢" patterns do not match a veto.

| Raw line | L1 |
| --- | --- |
| `Nia Marlow: ok` | Drop. Ack |
| `me: [Sticker]` | Drop |
| `me: <msg><voicemsg length="3"/></msg>` | Drop. Voice XML |
| `Nia Marlow: paid 48` | Drop. Amount. Do not redact-and-forward a payment line |
| `me: Skip the clam chowder place next time, too salty — the harbor sushi spot was much better` | Keep. `me` attitude sentence |

L2 writes one review row. It paraphrases. It does not paste the thread, and it does not confirm a spouse edge that was not already confirmed.

| Date (local tz) | Chat | One-sentence redacted summary | Confidence | Status |
| --- | --- | --- | --- | --- |
| 2026-03-08 | Nia Marlow (1:1) | Ellis would skip the salty clam-chowder place next time and preferred the harbor sushi spot. | high | pending |

**After that one `ontology confirm`.** The next answer may use the veto: skip the clam-chowder place, prefer the harbor sushi spot, gift unchanged. Confidence `high` did not skip the confirm. A batch confirm is still forbidden.

Confirmed household the example server already serves (the veto is not an edge here):

```mermaid
flowchart LR
  Nia[Nia Marlow] ---|spouse| Ellis[Ellis Marlow]
  Nia ---|parent| Tansy[Tansy Marlow]
  Ellis ---|parent| Tansy
  Tansy ---|attends| School[Cinder Wharf Conservatory]
  Tansy ---|event| Night[Star-map night]
```

## Why neither extreme works

| Approach | What goes wrong |
| --- | --- |
| Keyword rules only | Misses "I'm lukewarm on this", "don't buy that", "better to take piano than X", "next time never". The extractor keys off "likes", "loves", and "喜欢" |
| Full history into the model | Tens of thousands of messages. Acks and stickers spend the window. Amounts, verification codes, and clinical detail ride along |

L1 is where the tokens are saved. L2 only sees what L1 already redacted and capped.

## Funnel

| Tier | Where it runs | What it decides |
| --- | --- | --- |
| L0 | `sessions`, then `stats` on a short list | Which chats are worth opening |
| L1 | Local script over CLI output | Which lines may exist downstream, and in which topic |
| L2 | Model, on that text only | One pending sentence per kept point |
| L3 | The user, then `ontology confirm` / `reject` | What may enter the graph |

L0 and L1 are recall and safety. L2 is wording. L3 is the only promotion.

### L0 — Recency-capped session profiling

`sessions` is already ordered by recent activity. Classify before you read a body:

| Class | Usual contents | L0 treatment |
| --- | --- | --- |
| 1:1 | One other person | Candidate when recent, or on the must-check list |
| Small group | Household, class, a lesson, a handful of people | Candidate. The title is a prior |
| Large group | Hundreds of members | High volume, low personal-graph signal. See priors |
| Official account, notification, collapsed folder | Service traffic, or a folder of muted groups | Skip unless the user names it |

- Per-session `stats` costs about 9–10 seconds. Four hundred cold chats stall past 50 minutes.
- Stat the top ~150–250 recently active candidates, plus must-check family, school, teacher, and spouse 1:1 chats. The must-check list may be cold.
- Leave the rest of the tail as "not profiled". That is different from "empty" and different from "unreadable".
- Start L1 on the hot set. Widen on a later pass after the user has seen a review.

### L1 — Denoise, redact, bucket

The script's stdout is the only chat text a model should receive.

**Drop**

- Acks with nothing else: "ok", "received", "好", "收到".
- Stickers and emoji-only lines.
- `[image]`, `[voice]`, and other bracketed media markers.
- Raw link cards and mini-program cards.
- Voice XML and other tag soup (`<msg`, `<voicemsg`, app-message wrappers).

**Rank, then cap.** Sort before the cap:

1. The user's own messages. Highest density is a `me` line with preference, rejection, comparison, or decision wording: "prefer", "lukewarm on", "don't buy", "next time never", "better than", "一般", "别买", "下次别", "不如".
2. The other person in a 1:1.
3. Group announcements.

**Buckets.** One home per line. Cap snippets per session per bucket. If a line fits two buckets, keep it in the tighter one and name the other topic in the L2 summary.

- Food and shopping habits.
- Children's interests, activities, and gift clues.
- Household and travel plans.
- Personal tools, work, and learning.
- Top 1:1 contacts (who talks with the user), separate from what they said.

**Redact or drop before L2**

| Drop the line | Replace with `[redacted]`, or drop if the sensitive part is the point |
| --- | --- |
| Medical, dental, and clinical content. A marker inside a diagnosis is still a diagnosis | Phone numbers, ID numbers, card numbers, verification codes |
| Amounts, tickers, and position sizes. "eat / buy / take / 吃 / 买 / 上" hit these as well as food | Exact street numbers, unit numbers, student IDs |

If a bucket named "food" still contains a lab noun or a currency figure, the script failed. L2 does not get the file.

**Log every run**, overall and per high-volume thread: raw and L2-bound messages, characters, and estimated tokens. Name the estimator (characters/4 is fine).

### L2 — One sentence, still pending

Input is the redacted, capped snippets only. One row per kept point:

`date (local timezone) + chat name + one-sentence redacted summary + confidence + pending`

- The date is when the message was sent, in the user's local timezone.
- The chat name is the display name you successfully read.
- The summary is a paraphrase. A raw transcript, including a short recognizable quote, is not a review line.
- Confidence is `low`, `medium`, or `high`. It does not change `pending`.
- Invent no legal name from a nickname, a remark, or a wxid. "Tansy M." stays "Tansy M." until the user confirms the merge.
- Instantiate no large-group roster as colleagues or relatives. One person the user actually spoke about can be a pending proposal. The member list cannot.

The Marlow row in the walkthrough above is the shape. An unusable row pastes the thread, keeps `paid 48`, or promotes Brass Lantern Studio.

### L3 — Confirm one id

L2 output has the same standing as `ontology review`. The user accepts or rejects one item. Yes maps to `ontology confirm <id>`. No maps to `ontology reject <id>`. `reject` stays suppressed on later `extract` runs. `reopen` only after the user says the rejection was a mistake.

A deep-dive sentence with no proposal id stays in the review report. Do not edit `graph.db`, invent an id, or call a write API. MCP serves confirmed facts. `get_evidence` returns `not_confirmed` for the rest on purpose.

## Benchmark

Field shape to check a real run against. These ratios are the public numbers. Absolute counts from a person's export are not.

| Scope | Compression, raw → L2-bound |
| --- | --- |
| Whole export | ~30× fewer estimated tokens, ~50× fewer characters |
| One high-volume spouse 1:1 | ~100×–150× |

Character compression runs ahead of token compression because the deleted lines are short and the kept lines are denser. Track both. A run far from these ratios is still shipping noise, or it deleted the attitude lines. Fix the script. Do not paste more raw history into the model to compensate.

| Stage | Characters | Estimated tokens |
| --- | --- | --- |
| Raw export | 1 | 1 |
| L2-bound, overall | ~1/50 | ~1/30 |
| L2-bound, one high-volume spouse 1:1 | — | ~1/100 to ~1/150 |

The five-line Marlow toy is a picture of what to drop. It is not this benchmark.

## Priors that outrank volume

| Prior | Use it for | Do not treat it as |
| --- | --- | --- |
| Remark or alias | A stable label the user chose. Keep it beside a nickname when they disagree | A civil name you invented to reconcile them |
| Session title | Routing into L1: spouse 1:1, 1v1 lesson group, child's class group, alumni group, neighborhood group-buy | A confirmed school, employer, membership, or kinship |
| Form of address ("X's mom", "brother-in-law", "Boss X") | A pending proposal, with "X" left as the surface form | An auto-confirmed relation or job title |
| 12-month count for family and teachers, plus the all-time count | Whether the chat is must-check. A parent can have 0 messages in 6 months and hundreds in months 6–12 | A reason to call a quiet half-year "no relationship" |
| Member-count cap, title prior, or an explicit whitelist | Keeping a large group | Top-N by message volume. Hundreds of members is a feed |

Write no raw wxid into the report, the graph, a log you might commit, or a chat with the user. The example fixture's placeholder ids exist so the parser has a shape. They are not a format to echo.

## `wechat-cli` checklist

Read-only commands only: `sessions`, `history`, `search`, and per-session `stats`. If `ontology auth wechat` exits 2, repeat its message and stop. Do not run `wechat-cli init`. Do not open `all_keys.json`.

| Symptom | Usual cause | What you do |
| --- | --- | --- |
| The dive stalls for most of an hour before L1 | Serial `stats` on 400+ cold chats (~9–10s each) | Cap at ~150–250 plus the must-check list. Mark the tail "not profiled" |
| Exit 0 and 0 messages | `history --json` returned strings, and the parser kept only dicts | Parse the strings. Inspect one payload locally before calling the chat empty |
| Session last-active is months newer than any line you can quote | Local DB sync lag. Two clocks | Print both on the first screen of the report. The missing months were not read |
| Listed in `sessions`, `history` by display name fails | Emoji or other special characters, a changed remark, or a collapsed group folder | Try an alias. Then mark unreadable: display name plus failure class. No wxid |
| A "food" or "buy" hit contains a clinic line, an amount, or a ticker | Keyword false positive, or voice XML | Drop those in L1. L2 is not the filter |

### String messages

A JSON payload that exits 0 can still look like this. The words are the preference class, not a stored transcript. `me` is the account owner.

```text
[YYYY-MM-DD HH:MM] me: lukewarm on that, better to take piano than X
[YYYY-MM-DD HH:MM] <display name>: received
```

Parse timestamp, sender, and content. Rank `me` in L1. Drop XML, placeholders, and acks. When the CLI gave no message id, do not invent a graph locator. `parse_wechat_history` ignores non-dict messages, so an empty `ontology extract --source wechat` plus a non-empty session list is this failure until you inspect one raw payload. Do that locally. Do not paste the payload into a hosted chat.

### Two clocks

Record session-list recency and the oldest and newest timestamp actually present in `history` or `search`. An illustrative gap, not a real session:

```text
spouse 1:1 — session list last-active 2026-11-02; history visible 2025-12-01 .. 2026-06-18
```

The months after 2026-06-18 were not read. Say that. Do not close the gap from a phone backup or a key file. Widen the CLI window only when the tool documents a cursor. Otherwise the visible range is the range of the dive.

### Unreadable names

Retry with an alias or remark when the CLI exposes one. When both fail, the report line is: display name, failure class (`name lookup failed`, `alias missing`, `collapsed folder`). An unreadable chat is not an empty chat, and it is not permission to guess the contents.

## Review report skeleton

Fill this on the user's machine. It is the deep-dive equivalent of `ontology review`. Do not commit it.

```text
Visibility
- <display name>: session last-active <date>; history visible <start> .. <end>
- <display name>: unreadable (<failure class>); alias tried / none; wxid omitted
- Not profiled (cold tail, outside L0 cap): <count>

Funnel
- raw: <messages> msgs, <characters> chars, ~<tokens> tokens (<estimator>)
- L2-bound: <messages> msgs, <characters> chars, ~<tokens> tokens
- compression: <character ratio>× chars, <token ratio>× tokens
- <spouse 1:1 or other high-volume thread>: <token ratio>× tokens

Pending (not facts)
- <local date> | <chat name> | <one redacted sentence> | <low|medium|high> | pending

Must-check window
- <family or teacher chat>: last 6 months <n>, months 6–12 <n>, all-time <n>
```

Read the pending lines aloud grouped by bucket. Ask for a decision per item. Yes is one `ontology confirm`. No is one `ontology reject` when a proposal id exists, and a line you do not bring back on the next refresh when it was only a deep-dive sentence.

## What stays in force

- One id at a time, after an explicit yes in this conversation. "Looks right" from the agent is not a yes.
- No reading, copying, or passing `all_keys.json`. No `wechat-cli init`.
- Bind `127.0.0.1` only. ChatGPT on the web, mobile, and custom GPTs cannot call that address. Offer no tunnel and no public HTTPS wrapper.
- The worked example is the fictional Marlow household of Cinder Wharf. Pending stays pending.
- Do not commit `.personal-ontology/`, tokens, client secrets, `*.db`, or a chat export.
