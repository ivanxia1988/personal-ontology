# Deep-dive playbook

Field notes for a high-recall pass over local chat, especially WeChat via `wechat-cli`. The operating contract is [SKILL.md](SKILL.md). This file is why the funnel has four tiers, what the compression numbers mean, and how the CLI lies by exiting 0.

This repository is public. Examples are abstract ("spouse 1:1 chat", "child's class group", "alumni group") or they use the fictional Marlow household of Cinder Wharf. Real names, schools, employers, group titles, cities, brands, handles, and chat text do not belong in this file, in a commit, or in a hosted chat. Funnel counts measured on a real export stay on that machine. The ratios below are the only numbers that belong in the public docs.

`ontology extract` stays the default. It is a local heuristic, and it would rather miss a sentence than store a joke as fact. A deep dive is the extra pass when the user wants the spoken preferences those rules skip. Every hit is still pending.

## Why the two obvious methods fail

Pure keyword rules miss the way people actually choose. The extractor looks for explicit patterns such as "likes", "loves", and "喜欢". A sentence shaped like "I'm lukewarm on this", "don't buy that", or "better to take piano than X" carries a preference and matches none of those patterns. So does a comparison, a refusal, or "next time never". Recall from a closed verb list is low on everyday trade-offs, which is most of what a gift or a household question needs.

Dumping the raw history into a model fails the other way. A busy account is tens of thousands of messages. Most of them are acks, stickers, announcements, and cards. The same threads also carry payment amounts, verification codes, and clinical detail. The model spends the context window on noise and sees values the review item must never contain.

The funnel keeps the recall of a semantic pass and the token budget of a local filter. L1 is the whole saving. L2 only sees what L1 already redacted and capped.

## Funnel

| Tier | Where it runs | What it decides |
| --- | --- | --- |
| L0 | `sessions`, then `stats` on a short list | Which chats are worth opening |
| L1 | Local script over CLI output | What text is allowed to exist downstream, and under which topic |
| L2 | Model, on that text only | One pending sentence per kept point |
| L3 | The user, then `ontology confirm` / `reject` | What may enter the graph |

L0 and L1 are recall and safety. L2 is wording. L3 is the only promotion.

### L0 — Recency-capped session profiling

`sessions` is already ordered by recent activity. Classify the row before you read a body:

| Class | Usual contents | L0 treatment |
| --- | --- | --- |
| 1:1 | One other person | Candidate when recent, or when it is on the must-check list |
| Small group | Household, class, a lesson, a handful of people | Candidate. The title is a prior |
| Large group | Hundreds of members | High volume, low personal-graph signal. See the large-group rule |
| Official account, notification, collapsed folder | Service traffic, or a folder of muted groups | Skip unless the user names it |

Per-session `stats` costs about 9–10 seconds. Four hundred cold chats are most of an hour, and the rest of the dive waits behind that queue. In practice the tail stalls past 50 minutes and teaches you nothing you needed before L1.

Run `stats` on the top ~150–250 recently active candidates, plus an explicit must-check list: family chats, school and teacher chats, the spouse 1:1. The must-check list is allowed to be cold. The rest of the cold tail stays unstated. Start L1 on the hot set while you still have budget. A second pass can widen the list after the user has seen a review, which is cheaper than blocking the first report on every silent group.

### L1 — Denoising, redaction, buckets

This script's stdout is the only chat text a model should receive. Do not tee the raw history into the context "so the model can double-check".

Drop low-information lines:

- Short acks: "ok", "received", "好", "收到", and the same words with nothing else in the line.
- Stickers and emoji-only lines.
- Placeholders: `[image]`, `[voice]`, and the same kind of bracketed media marker.
- Raw link cards and mini-program cards.
- Voice-message XML and any other payload that is a tag soup (`<msg`, `<voicemsg`, app-message wrappers) rather than words.

Rank what remains. Attitude density is highest in lines the account owner sent. A `me` line with a preference, a rejection, a comparison, or a decision ("prefer", "lukewarm on", "don't buy", "next time never", "better than", "一般", "别买", "下次别", "不如") is worth more than a page of inbound chatter. Next is the other person in a 1:1, because a household decision is often one turn of each. Group announcements go last: they are long, they name institutions, and they rarely state what this user wants.

Signal order, applied as a sort before the cap, not as a vibe at L2:

1. The user's own messages.
2. The other person in a 1:1.
3. Group announcements.

Bucket the keepers, and cap snippets per session per bucket. The cap is what keeps a single spouse thread from eating the whole window. Practical buckets:

- Food and shopping habits.
- Children's interests, activities, and gift clues.
- Household and travel plans.
- Personal tools, work, and learning.
- Top 1:1 contacts: who actually talks with the user, as a contact prior, separate from what they said.

A line can sit in one bucket. When it fits two, keep it in the bucket with the tighter cap and note the other topic in the L2 summary, so the same sentence is not synthesized twice.

Hard-redact before a line is eligible for L2. Replace with a fixed marker such as `[redacted]`, or drop the line when the sensitive part is the point of the line:

- Phone numbers, national or other ID numbers, card numbers, verification codes.
- Payment amounts.
- Exact street numbers and unit or apartment numbers. A neighborhood name is already more specific than a review item needs; the number goes.
- Student IDs.

Drop medical, dental, and clinical content entirely. A redaction marker inside a diagnosis is still a diagnosis. Those lines do not go to L2, do not go into the review report, and do not go into the graph.

Keyword search makes this worse, not better. Everyday verbs ("eat", "buy", "take", "吃", "买", "上") also hit clinic visits, payment amounts, and investment tickers or positions. Filter XML, amounts, tickers, positions, and medical text in L1. L2 is not the safety net. If a bucket named "food" still contains a lab noun or a currency figure, the script failed and the model does not get to see the file.

Log the funnel on every run, overall and for each high-volume thread you capped:

- Raw messages, characters, and estimated tokens.
- L2-bound messages, characters, and estimated tokens.
- The estimator (characters/4 is fine). Name it in the log so two runs compare.

Field benchmark, as a shape to check the script against:

| Scope | Compression, raw → L2-bound |
| --- | --- |
| Whole export | ~30× fewer estimated tokens, ~50× fewer characters |
| One high-volume spouse 1:1 | ~100×–150× |

Character compression runs ahead of token compression because the deleted lines are short, and the kept lines are denser prose. Track both. A run far from these ratios is still shipping noise, or it deleted the attitude lines the dive exists to find. Fix the script. Do not compensate by pasting more raw history into the model.

Illustrative index only, so the log has a target shape. These are not counts from a person:

| Stage | Characters | Estimated tokens |
| --- | --- | --- |
| Raw export | 1 | 1 |
| L2-bound, overall | ~1/50 | ~1/30 |
| L2-bound, one high-volume spouse 1:1 | — | ~1/100 to ~1/150 |

### L2 — Synthesis

Input is the redacted, capped snippets and nothing else. Output one review item per kept point, in one line:

`date (local timezone) + chat name + one-sentence redacted summary + confidence + pending`

The date is when the underlying message was sent, in the user's local timezone, not the timezone of the machine running the agent. The chat name is the display name you successfully read. The summary is a paraphrase after redaction. Confidence is `low`, `medium`, or `high` and describes the model's uncertainty. It does not change the status. The status word is `pending`.

A usable item (abstract; not a real thread):

```text
2026-04-02 (local) | spouse 1:1 | Account owner is lukewarm on buying another X and would rather put that toward piano. | medium | pending
```

An unusable item pastes the thread, includes an amount or a clinic sentence, promotes the chat to a confirmed spouse edge, or expands a nickname into a legal name. In the fictional example graph, Brass Lantern Studio and the contact "Tansy M." are pending on purpose. A deep dive does not "finish" them. "Tansy M." stays the display string until the user confirms a merge with Tansy Marlow.

Also refuse these L2 moves:

- A raw transcript, including a short quote a person would recognize as their own words. The review line is the sentence above.
- A legal name invented from a nickname, a remark, or a wxid.
- A member list of a large group turned into colleagues, classmates, or relatives in bulk. One named person in a sentence the user spoke can be a pending proposal. The roster cannot.

### L3 — Confirmation and persistent state

L2 output is a review list with the same standing as `ontology review`. The user accepts or rejects one item. Map a yes to `ontology confirm <id>` and a no to `ontology reject <id>`. One id at a time. `reject` stores the rejection so a later `extract` does not raise the same guess. `reopen` only after the user says the rejection was a mistake.

A deep-dive sentence that has no proposal id is still pending. It lives in the review report. It is not a reason to edit `graph.db`, to invent an id, or to call a write API the MCP server does not expose. MCP serves confirmed facts. `get_evidence` returns `not_confirmed` for the rest on purpose.

## Priors that outrank message volume

Remarks and aliases are more stable than nicknames. People change nicknames; a remark is the user's own label. Keep both strings when they disagree. Pick no civil name to reconcile them. Write no raw wxid into the report, the graph, a log you might commit, or a chat with the user. The example fixture's placeholder ids exist so the parser has a shape; they are not a format to echo.

Session and group titles are strong priors, and they are available before L1 reads a body. Use them to decide what enters the L1 queue:

- Spouse or other household 1:1.
- A 1v1 lesson group.
- A child's class group.
- An alumni group.
- A neighborhood group-buy.

The title tells you the chat is worth opening. It does not confirm a school, an employer, a membership, or a kinship. "Alumni group" in the queue is a routing decision. An `attends` or `works_at` edge still waits for L3.

Forms of address are the same kind of clue. "X's mom", "brother-in-law", and "Boss X" are enough to draft a pending proposal. They are not an auto-confirmed legal relation or job title. Leave "X" as the surface form. Guess no full name that would make the proposal look confirmed.

Time window for family and for teachers: 12 months, plus the all-time count beside it. Family messaging is bursty. A parent can have 0 messages in the last 6 months and hundreds in months 6–12, and still be the closest relative in the account. A 6-month cutoff ranks them as a stranger. Report both counts, and let the 12-month count decide whether the chat is must-check. The all-time count stops you from calling a quiet year "no relationship" when older history is simply outside the window you opened.

Large groups: hundreds of members produce a feed. Sorting chats by message count selects that feed and crowds out the spouse 1:1 and the class group. Keep a large group only when a member-count cap already considers it small enough, or the title prior says it is family, class, or a lesson, or the user whitelisted it. Naive top-N by volume is the wrong ranking.

## `wechat-cli` diagnostics

Read-only commands only. `sessions`, `history`, `search`, and per-session `stats` are in scope for this pass. `wechat-cli init` is not. `all_keys.json` is not. If `ontology auth wechat` exits 2, repeat its message and stop.

### Serial `stats`

The bottleneck is the round trip, not the JSON. Truncate with the L0 cap plus the must-check list. Record chats you did not stat as "not profiled", which is different from "empty" and different from "unreadable". A later pass can stat them. This pass must not block on them.

### `history --json` string messages

`messages` entries are not always objects. A payload that parses as JSON and exits 0 can still look like this (shape only; the words are the preference class from this playbook, not a stored transcript):

```text
[YYYY-MM-DD HH:MM] me: lukewarm on that, better to take piano than X
[YYYY-MM-DD HH:MM] <display name>: received
```

wrapped as strings inside `messages`. `me` is the account owner.

A parser that keeps only dicts (`sender`, `content`, `id`) drops every string and reports 0 messages. Exit code 0 means the CLI ran. It does not mean the chat is empty. Check the element type before trusting the count.

Parse a string line into timestamp, sender, and content. Treat a sender of `me` as the account owner so L1 can rank it. Drop the line in L1 when the content is XML, a placeholder, or an ack. When the CLI gave no message id, do not invent a graph locator from the display name. Hold the item in the review report until a real locator exists.

The built-in adapter `parse_wechat_history` ignores non-dict messages. An `ontology extract --source wechat` that reports 0 messages while `sessions` is non-empty is this failure until you inspect one raw payload. Do that inspection locally, and do not paste the payload into a hosted chat.

### Visibility window mismatch

The session row's last-active timestamp and the newest line `history` or `search` will return are different clocks. Local DB sync lag is the usual reason. The session list can say the chat moved this month while the newest readable message is several months older.

Record both, and put them in the first screen of the review report:

- Session-list recency: the last-activity time on the session row.
- Visible range: the oldest and newest timestamp actually present in `history` / `search` output for that chat.

An illustrative gap, not a real session:

```text
spouse 1:1 — session list last-active 2026-11-02; history visible 2025-12-01 .. 2026-06-18
```

The months after 2026-06-18 were not read. Say that in the report. Do not close the gap by scraping another store, a phone backup, or a key file. Widen the CLI window if the tool has a documented cursor; otherwise the visible range is the range of the dive.

### Display-name lookup and collapsed groups

Some chats list in `sessions`, and may list members, while `history` by display name fails. The usual causes are emoji or other special characters in the title, a remark that changed after the session row was cached, and a collapsed group folder whose folder name is not a chat the history command can open.

Try an alias or remark when the CLI exposes one. When both lookups fail, mark the chat unreadable in the review report: display name plus the failure class (name lookup failed, alias missing, collapsed folder). Omit the wxid even if the JSON included one. An unreadable chat is not an empty chat, and it is not permission to guess what was said in it.

### Keyword false positives and XML

Build topic queries from the buckets, then assume the hits are dirty. "Buy" returns orders and also tickers. "Take" returns activities and also medication. "Eat" returns food and also clinical follow-ups. Voice messages often arrive as XML with a transcription field buried in attributes, or with no transcription at all.

L1 drops the XML document, drops lines whose remaining text is an amount or a position, and drops clinical lines. A ticker symbol or a position size is not a shopping habit. Leaving them for L2 to "ignore" is how they end up in a summary.

## Review report skeleton

Fill this on the user's machine. It is the deep-dive equivalent of `ontology review`. It is not a file to commit.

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

Group the pending lines by bucket when you read them aloud. Ask for a decision per item. The user's yes maps to one `ontology confirm`. The user's no maps to one `ontology reject` when a proposal id exists, and to a line you do not bring back on the next refresh when it was only a deep-dive sentence.

## What this playbook leaves in place

- Confirm one id at a time, after an explicit yes in this conversation. A batch confirm is still forbidden. "Looks right" from the agent is not a yes.
- No reading, copying, or passing `all_keys.json`. No `wechat-cli init`.
- Bind `127.0.0.1` only. ChatGPT on the web, mobile, and custom GPTs cannot call that address. Offer no tunnel and no public HTTPS wrapper.
- The worked example is the fictional Marlow household of Cinder Wharf. Tansy's confirmed interests in the example are tin whistles, river stones, and illustrated star maps, from `gmail:message/msg-gifts`. Pending stays pending.
- Do not commit `.personal-ontology/`, tokens, client secrets, `*.db`, or a chat export.
