# 个人本体

本地优先的个人图谱。只读 Gmail 和本机微信，整理出人、组织和关系；不确定的身份合并、家人、学校、雇主先停在待确认列表。你点头之后，本机 MCP（`127.0.0.1`）才把它们交给 Cursor、Claude Desktop 或 Codex。回答“你怎么知道的”时，必须带证据指针。

仓库里的例子是虚构的 Marlow 一家，住在并不存在的 Cinder Wharf。不要把真实的家庭、学校、公司、邮箱或聊天写进提交。英文说明见 [README.en.md](README.en.md)。

## 效果示例

问句：

> 这周末想和家人吃饭，再给 Tansy 准备一份礼物。

**没有个人本体**时，回答是泛泛的网上建议：

> 订一家评价高的港口蛤蜊浓汤馆，礼物买一套这个年纪常送的积木。

**接上已确认图谱**之后（`ontology serve --example` 里虚构用户已经点头的那些事实）：

> Tansy Marlow 8 岁，生日 3 月 14 日，是 Nia Marlow 和 Ellis Marlow 的女儿，在 Cinder Wharf Conservatory 上学，4 月 18 日去 Star-map night。已经确认的喜好是锡哨、河边的石头、插图星图。礼物从这里面挑，证据是 `gmail:message/msg-gifts`。图谱里还没有已确认的餐厅偏好。Brass Lantern Studio 和微信显示名 “Tansy M.” 仍待确认，所以不写进答案。

**再确认下面那一条深挖提案之后**，同一问句会带上明确的否决：

> 晚饭避开太咸的蛤蜊浓汤店。Ellis 说过港口寿司那家更好。礼物仍是锡哨或插图星图。

这条否决不在示例服务器里，要等你对那一行说同意。完整走查在 [深挖手册](skills/personal-ontology/deep-dive-playbook.md#marlow-walkthrough)。

### 漏斗压缩（虚构的 Marlow 线程）

设定：微信账号是 Ellis 的，会话是和 Nia 的 1:1。下面五行是编出来演示形状的，不是导出的聊天，也不是真实馆子。

| 原始行 | L1 |
| --- | --- |
| `Nia Marlow: ok` | 丢掉 |
| `me: [Sticker]` | 丢掉 |
| `me: <msg><voicemsg length="3"/></msg>` | 丢掉（语音 XML） |
| `Nia Marlow: paid 48` | 丢掉（金额） |
| `me: Skip the clam chowder place next time, too salty — the harbor sushi spot was much better` | 留下。这是自己写的态度句 |

L2 只产出待确认的一行：

| 日期（本地时区） | 会话 | 一句脱敏摘要 | 置信度 | 状态 |
| --- | --- | --- | --- | --- |
| 2026-03-08 | Nia Marlow（1:1） | Ellis 下次不想去太咸的蛤蜊浓汤店，更喜欢港口寿司那家。 | high | pending |

已确认的家庭切片（示例图谱；虚线项不在图里）：

```mermaid
flowchart LR
  Nia[Nia Marlow] ---|spouse| Ellis[Ellis Marlow]
  Nia ---|parent| Tansy[Tansy Marlow]
  Ellis ---|parent| Tansy
  Tansy ---|attends| School[Cinder Wharf Conservatory]
  Tansy ---|event| Night[Star-map night]
```

Tansy 另外确认了：8 岁，生日 3 月 14 日，喜欢锡哨、河边的石头、插图星图。Brass Lantern Studio、显示名 “Tansy M.”、以及上面那条餐厅否决，都还是 pending。

现场量级（真实导出的形状，不是这五行玩具线程）：整体大约少 30× token、少 50× 字符；一条高量的配偶 1:1 大约 100×–150×。数字只留在你自己的机器上。

## 一键安装与使用

### 第 1 步 — 一条命令装好 CLI 和 Agent Skill

**方式 A（一行）**

```bash
curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | bash
```

默认 `ONTOLOGY_AGENT=auto`：只装进已经存在的 `~/.claude`、`~/.codex`、`~/.cursor`。三个都要，或机器上还没有这些目录：

```bash
curl -fsSL https://raw.githubusercontent.com/ivanxia1988/personal-ontology/main/install.sh | ONTOLOGY_AGENT=all bash
```

需要 Python 3.11 或更新。`install.sh` 的顺序是：已有 `uv` 就用 `uv tool install`；否则用 `pipx`；再否则，只有 `python3` 已经是 3.11 或更新时才用 `python3 -m pip install --user`。如果 `python3` 更旧（例如 macOS Command Line Tools 自带的 3.9.6，pip 21.2 会忽略 `requires-python`，装出一个没有 `ontology` 命令的空包），脚本会改用官方安装器自动安装 `uv`（`https://astral.sh/uv/install.sh`），然后 `uv tool install`。设置 `ONTOLOGY_NO_AUTO_UV=1` 可以拒绝自动安装并退出，而不是落到旧 pip。装完后脚本会确认 `ontology` 存在且 `ontology --version` 成功。如果 `~/.local/bin` 不在登录 shell 的 PATH 里，脚本会打印一行命令，把该目录追加进 `~/.zshrc` 或 `~/.bashrc`。

**方式 B（直接用 uv，两行）**

```bash
uv tool install git+https://github.com/ivanxia1988/personal-ontology.git
ontology install-skill --agent all
```

### 第 2 步 — 十秒试用，或接上你自己的数据

零配置示例（虚构的 Marlow 一家，不需要账号）：

```bash
ontology serve --example
```

另一个终端：

```bash
curl -fsS http://127.0.0.1:8371/health
ontology connect
```

`GET /` 和 `GET /health` 都返回 HTTP 200 的 JSON：`status` 是 `ok`，`version` 是包版本，`mode` 是 `example`（自己的图谱则是 `personal`），`mcp_url` 是 MCP 地址。浏览器打开 `/mcp` 会停在 SSE 上，健康检查用 `/` 或 `/health`。

`ontology serve --example` 把示例库放在缓存目录（`$XDG_CACHE_HOME/personal-ontology/example`，否则 `~/.cache/personal-ontology/example`）。它不会创建 `~/.personal-ontology/`，也不会往那里写空的 `config.json`。要换目录就显式传入 `ontology --home DIR serve --example`。

保持 `serve` 不要关。使用 HTTP MCP 时，`ontology serve`（或 `ontology serve --example`）必须一直运行。`ontology connect` 会打印 Claude Code、Codex、Cursor 可直接粘贴的 MCP 配置，并提醒把片段追加进已有的 `~/.codex/config.toml`、`~/.cursor/mcp.json` 或 `.cursor/mcp.json`，不要整文件覆盖。导入地址默认是 `http://127.0.0.1:8371/mcp`。然后问 Tansy 想要什么礼物、你怎么知道。已确认的答案只用锡哨、河边的石头、插图星图、8 岁和 Cinder Wharf Conservatory。Brass Lantern Studio 和 “Tansy M.” 不应当成事实。

不想开着服务：`ontology serve --example --self-check`。退出码 0，并且输出里有 `tin whistle`，示例图谱就是好的。

自己的数据：

```bash
ontology init
ontology auth gmail --client ~/secrets/gmail-desktop.json
ontology auth wechat
ontology extract
ontology review
```

Gmail 客户端和微信 CLI 的细节在下面「接上你自己的数据」。

### 第 3 步 — 在 Claude Code、Codex、Cursor 里用一句话

> 使用 personal-ontology 技能，从我的 Gmail / 微信抽出一份草稿，让我逐条确认。

> Use the personal-ontology skill to extract a draft from my Gmail/WeChat and let me review it.

技能只教代理流程。图谱仍然要 `ontology serve`。代理不应该自己确认身份合并或关键关系，也不应该打开 `all_keys.json`。

<details>
<summary>手动安装 / Manual install from source</summary>

需要 Python 3.11 或更新。只带 Command Line Tools 的 macOS 上，`python3` 往往是 3.9，旧 pip 会忽略 `requires-python`。那种环境请用上面的 `install.sh`（需要时会自动安装 `uv`；`ONTOLOGY_NO_AUTO_UV=1` 则拒绝并退出），或先安装 Python 3.11+。

克隆一次：

```bash
git clone https://github.com/ivanxia1988/personal-ontology.git ~/src/personal-ontology
cd ~/src/personal-ontology
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
ontology install-skill --agent auto
```

不想走 CLI 时，把技能目录链到代理配置里。`SRC` 必须同时包含 `SKILL.md` 和 `deep-dive-playbook.md`。`ln -sfn` 会跟着仓库更新；想要一份拷贝就把 `ln -sfn "$SRC"` 换成 `cp -R "$SRC"`。项目级命令要在那个项目的根目录里跑。

```bash
SRC=~/src/personal-ontology/skills/personal-ontology
mkdir -p ~/.claude/skills && ln -sfn "$SRC" ~/.claude/skills/personal-ontology
mkdir -p .claude/skills && ln -sfn "$SRC" .claude/skills/personal-ontology
mkdir -p ~/.codex/skills && ln -sfn "$SRC" ~/.codex/skills/personal-ontology
mkdir -p .agents/skills && ln -sfn "$SRC" .agents/skills/personal-ontology
mkdir -p ~/.cursor/skills && ln -sfn "$SRC" ~/.cursor/skills/personal-ontology
mkdir -p .cursor/skills && ln -sfn "$SRC" .cursor/skills/personal-ontology
```

| 代理 | 全局 | 项目内 |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/personal-ontology/` | `.claude/skills/personal-ontology/` |
| Codex | `~/.codex/skills/personal-ontology/` | `.agents/skills/personal-ontology/` |
| Cursor | `~/.cursor/skills/personal-ontology/` | `.cursor/skills/personal-ontology/` |

流程正文是 [skills/personal-ontology/SKILL.md](skills/personal-ontology/SKILL.md)。高召回深挖在 [skills/personal-ontology/deep-dive-playbook.md](skills/personal-ontology/deep-dive-playbook.md)。

</details>

## 接上你自己的数据

数据在 `~/.personal-ontology/`（`--home` 或 `ONTOLOGY_HOME`）。里面有令牌和图谱，不要提交。

```bash
ontology init
ontology auth gmail --client ~/secrets/gmail-desktop.json
ontology auth wechat
ontology extract
ontology review
ontology confirm prp_替换成待确认的id
ontology serve
ontology connect
```

### Gmail

本工具不附带 client secret。你在自己的 Google Cloud 项目里创建一个 **Desktop app** 客户端，只启用 `https://www.googleapis.com/auth/gmail.readonly`。同意屏幕上如果出现发信、改信、删信，停下来。JSON 放在仓库外面。

授权之后，刷新令牌写到数据目录的 `gmail_token.json`（权限 `0600`）。程序只调用 `users.getProfile`、`messages.list` 和 `messages.get(format=metadata)`：邮件头和摘要，不是整封正文。没有图形界面时，这一步需要你能在本机打开浏览器。不要把客户端 JSON 或令牌贴到聊天里。

### 微信

PATH 上要有 `wechat-cli`（否则设置 `WECHAT_CLI`）。本工具只跑只读的 `sessions` 和 `history`（优先 `--json`）。它不读、不复制、不写 `all_keys.json`，也不替你执行 `wechat-cli init`。还没准备好时，先在微信已登录的终端里自己运行 `wechat-cli init`，再回来 `ontology auth wechat`。

`extract` 缺哪个来源就跳过哪个。`review` 给人看，`review --json` 给代理看。确认是一条一条做的。`ontology reject prp_...` 会记住拒绝，同一条线索刷新时不再出现。拒绝错了用 `ontology reopen prp_...`。

口头偏好（“下次别去那家”“不如……”) 本地规则经常抓不到。要补的话走深挖手册：先按最近活跃截断，在本地去噪并脱敏，模型只看短句，结果仍然逐条待确认。

## 什么立刻算数，什么必须等你点头

马上进入图谱的，是直接观察到的事实：

- 邮件头里的姓名和邮箱
- 微信会话里的显示名
- “这封邮件往来过”“在这个群里说过话”

停在待确认、MCP 里看不到的：

| 种类 | 例子 |
| --- | --- |
| 身份合并 | `Tansy` 和 `Tansy Marlow` 名字重叠，但字符串不同 |
| 关键关系 | 父母、配偶、就读、雇主、成员、参加某场活动 |
| 推断属性 | 兴趣、年龄、生日 |
| 只被提到的名字 | 句子里出现、还没有独立身份的人或组织 |

句子里的名字如果只对得上一个更完整的人名，会先记在那个人身上，同时仍留一条待确认的合并。两个都说得通时，不会偷偷选一个。抽取是本地规则，不是云端模型。它会漏，也会多提。宁可不进图谱，也不把一句玩笑写成事实。

## 隐私

- 图谱、令牌和 OAuth 客户端路径都在本机。没有遥测。
- Gmail 只有 `gmail.readonly`。代码里没有发送、修改或删除邮件的调用。
- 微信只通过本机 CLI 的只读命令。`all_keys.json` 会被拒绝或打码。
- MCP 默认只听 `127.0.0.1`。`0.0.0.0`、`::` 和其他网卡地址会被拒绝。
- `--allow-remote` 只能配一个明确的网卡地址，通配地址依然拒绝。这个服务没有登录。
- `.gitignore` 排除了 `.env`、`*.db`、`gmail_token.json`、`client_secret*.json`、`all_keys.json` 和 `.personal-ontology/`。

证据短句只交给你自己的本机代理。不要把邮箱或聊天复制到公网聊天里。

## 把图谱接到客户端

这是 MCP 服务，和上面的技能目录不是同一件事。`ontology serve` 和 `ontology connect` 都会打印地址。使用 HTTP 时保持 `ontology serve` 或 `ontology serve --example` 运行；服务停了，地址里就没有图谱。

先确认进程在听：

```bash
curl -fsS http://127.0.0.1:8371/health
```

`/` 和 `/health` 返回 `status`、`version`、`mode`（`example` 或 `personal`）和 `mcp_url`。下面的片段请追加到已有文件，不要覆盖 `~/.codex/config.toml`、`~/.cursor/mcp.json` 或 `.cursor/mcp.json`。

Cursor 用 HTTP：

```json
{
  "mcpServers": {
    "personal-ontology": {
      "url": "http://127.0.0.1:8371/mcp"
    }
  }
}
```

Claude Code 用 HTTP，追加到 `~/.claude.json` 或项目 `.mcp.json`：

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

Claude Desktop 多数仍用 stdio。`ontology connect --stdio` 会打印 `command` / `args`：`ontology serve --stdio`。

Codex 把下面两行追加进 `~/.codex/config.toml`（不要覆盖已有内容）：

```toml
[mcp_servers.personal-ontology]
url = "http://127.0.0.1:8371/mcp"
```

ChatGPT 的网页版、手机 App 和自定义 GPT 访问不了 `127.0.0.1`。自定义 GPT 只能调用公网 HTTPS。不要为了接上它把个人图谱暴露出去。桌面版如果没有本地 MCP 连接器，也不能用这个服务。在 Cursor、Claude Desktop 或 Codex 里问，再自己决定要不要把结论抄出去。

## 证据和刷新

`get_evidence` 只返回已确认的证据：`source`、`locator`（例如 `gmail:message/msg-gifts#attr:interests:tin-whistles`）、大约 400 字以内的 `snippet`、以及它支撑的关系或属性。待确认证据只在 `ontology review` 里。

`get_brief` 用来回答“这个孩子会喜欢什么”。名字对上多个人时，它会停下来让你消歧，不会把待确认的合并当成同一个人。其他工具：`search_entities`、`get_entity`、`get_relations`、`list_events`。

再跑一次 `ontology extract` 就是刷新。定位去重，确认过的还在，拒绝过的不会因为同一句话再出现。`serve --example` 在缓存目录重建 `example.db`，不写 `~/.personal-ontology/graph.db`，也不会在那里放空的 `config.json`。练习确认用临时目录：

```bash
ontology --home /tmp/ontology-practice init
ontology --home /tmp/ontology-practice extract --source example
ontology --home /tmp/ontology-practice review
```

用完可以删掉。不要对默认数据目录运行 `--source example`，否则虚构家庭会和真实图谱混在一起。

## 开发

Python 3.11 以上。

```bash
pip install -e ".[dev]"
pytest
```

测试覆盖：`serve --example` 能回答示例问题，未确认的关系不进读接口，非本机绑定会被拒绝，证据指针指回那句原文，以及一条真的在 `127.0.0.1` 上调用 `get_brief` 和 `get_evidence` 的测试。

## 命令

| 命令 | 作用 |
| --- | --- |
| `ontology install-skill` | 安装 Agent Skill。`--agent auto\|all\|claude\|codex\|cursor`，`--scope global\|project` |
| `ontology init` | 创建数据目录 |
| `ontology auth gmail --client FILE` | 用你的 Desktop 客户端做只读授权 |
| `ontology auth wechat` | 检查本机 wechat-cli，不碰密钥文件 |
| `ontology extract` | 抽取。`--source gmail\|wechat\|example\|all` |
| `ontology review` | 看待确认项。加 `--json` 给程序读 |
| `ontology confirm ID` | 写入图谱。一次一条 |
| `ontology reject ID` | 不写入，刷新时也不再提出 |
| `ontology reopen ID` | 把误拒的提案放回去 |
| `ontology serve` | 在 `127.0.0.1:8371` 提供 MCP。`--example` 不需要账号 |
| `ontology connect` | 打印导入地址和各客户端配置 |
