# 个人本体

个人本体是一个本地优先的小工具。它从你自己电脑上的只读 Gmail 和本机微信记录里，整理出人、组织、事件和关系，做成一张你能检查的图谱，再通过本机 MCP 交给 Cursor、Claude Desktop 或 Codex 使用。

它要解决的不是“把邮箱倒给模型”。不确定的身份合并，以及家人、学校、雇主这类关键关系，会停在待确认列表里。你点头之后，它们才成为图谱里的事实。代理回答“你怎么知道的”时，必须拿出证据指针：哪封邮件、哪条聊天、哪一句原文。

仓库里的例子是虚构的 Marlow 一家，住在并不存在的 Cinder Wharf。不要把真实的家庭、学校、公司、邮箱或聊天记录写进提交。

英文说明见 [README.en.md](README.en.md)。

## 五分钟，不需要账号

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
ontology serve --example
```

另开一个终端：

```bash
ontology connect --example
```

你会看到导入地址，默认是：

```text
http://127.0.0.1:8371/mcp
```

以及一段可以直接粘贴的 MCP 配置。在 Cursor 里打开 Settings → MCP，把这个 URL 加进去，或者把 JSON 写入 `~/.cursor/mcp.json`。保持 `ontology serve --example` 不要关。

然后问：

> What would be a good gift for Tansy Marlow, and how do you know?

确认过的事实是：Tansy 8 岁，喜欢锡哨（tin whistles）、河边的石头和星图，在 Cinder Wharf Conservatory 上学。证据来自示例邮件 `gmail:message/msg-gifts`。Brass Lantern Studio 和微信联系人 “Tansy M.” 故意留在待确认里，回答里不应该出现它们。

不想开服务、只想看这条问答是否成立：

```bash
ontology serve --example --self-check
```

退出码 0，并且输出里有 `tin whistle` 的证据片段，就说明示例图谱是好的。

## 接上你自己的数据

数据默认放在 `~/.personal-ontology/`。换目录用 `--home` 或环境变量 `ONTOLOGY_HOME`。这个目录里有令牌和图谱，不要提交。

```bash
ontology init
```

### Gmail：用你自己的桌面 OAuth 客户端

本工具不附带 client id 或 client secret。你在自己的 Google Cloud 项目里创建一个只给自己用的桌面客户端：

1. 打开 Google Cloud Console，选一个只属于你的项目。
2. 启用 Gmail API。
3. 配置 OAuth 同意屏幕。应用还在测试状态时，把你自己的 Google 账号加为测试用户。
4. 创建 OAuth 客户端，应用类型选 **Desktop app**。
5. 下载 JSON。把它放在仓库外面。
6. 授权范围只有 `https://www.googleapis.com/auth/gmail.readonly`。同意屏幕上如果出现发信、改信、删信，停下来，不要继续。

```bash
ontology auth gmail --client ~/secrets/gmail-desktop.json
```

浏览器会打开。同意之后，刷新令牌写到数据目录的 `gmail_token.json`，权限是 `0600`。程序只调用 `users.getProfile`、`messages.list` 和 `messages.get(format=metadata)`，要的是邮件头和摘要，不是整封正文。

没有图形界面时，这一步需要你能在本机打开浏览器。不要把客户端 JSON 或令牌贴到聊天里。

### 微信：用已经装好的 wechat-cli

```bash
ontology auth wechat
```

PATH 上要有 `wechat-cli`。名字不同就设置 `WECHAT_CLI`。工具只运行只读子命令 `sessions` 和 `history`（优先 `--json`）。

它不会读取、复制或写入 `all_keys.json`，也不会替你执行 `wechat-cli init`。密钥提取是 wechat-cli 自己的事。如果命令还没准备好，终端会告诉你：先在微信已登录的环境里自己运行 `wechat-cli init`，然后再回来 `ontology auth wechat`。

### 抽取、确认、服务

```bash
ontology extract
ontology review
ontology confirm prp_替换成待确认的id
ontology serve
ontology connect
```

`extract` 默认两个来源都试。缺哪个就跳过哪个，并告诉你怎么授权。只要一个来源可用，就会写入图谱。

`review` 给人看。`review --json` 给代理看。每条提案都带着证据定位和原文短句。

确认是一条一条做的。`ontology reject prp_...` 会留下拒绝记录，下次刷新同一条线索不会再冒出来。拒绝错了用 `ontology reopen prp_...`。

## 什么立刻算数，什么必须等你点头

直接观察到的事实会马上进入图谱，因为它们不是推断：

- 邮件头里的姓名和邮箱
- 微信会话里出现的显示名和用户名
- “这封邮件往来过”“在这个群里说过话”这种通信关系

下面这些会变成待确认提案。MCP 里看不到它们：

- 身份合并。`Tansy` 和 `Tansy Marlow` 这种名字重叠，但字符串并不相同
- 关键关系：父母、配偶、就读、雇主、成员、参加某场活动
- 推断出来的属性：兴趣、年龄、生日
- 只在句子里被提到、还没有独立身份的人或组织

句子里的一个名字，如果当时只对得上一个更完整的人名，会先记在那个人身上，同时仍保留一条待确认的合并。两个都说得通时，不会偷偷选一个。

抽取是本地规则，不是云端模型。它会漏掉很多，也会提出你不想要的关系。这是故意的：宁可不进图谱，也不把一句玩笑写成事实。口头上的偏好和取舍要另走 [深挖手册](skills/personal-ontology/deep-dive-playbook.md)：先按最近活跃截断会话，在本地去噪并脱敏，模型只看分桶后的短句，结果仍然逐条待确认。

## 隐私

- 图谱、令牌和 OAuth 客户端路径都在本机数据目录。没有遥测。
- Gmail 只有 `gmail.readonly`。代码里没有发送、修改或删除邮件的调用。
- 微信只通过本机 CLI 的只读命令。`all_keys.json` 在参数和输出里都会被拒绝或打码。
- MCP 默认只听 `127.0.0.1`。`0.0.0.0`、`::` 和其他网卡地址会被拒绝。
- `--allow-remote` 只能配一个明确的网卡地址，通配地址依然拒绝。不要为了让别的机器连上来而打开它。这个服务没有登录。
- `.gitignore` 排除了 `.env`、`*.db`、`gmail_token.json`、`client_secret*.json`、`all_keys.json` 和 `.personal-ontology/`。

证据短句会通过本机 MCP 交给你自己的代理。那是“你怎么知道的”所需要的。不要再把邮箱或聊天记录复制到一个公网聊天里。

## 在 Cursor 里导入

`ontology serve` 启动时，以及 `ontology connect`，都会打印导入地址和配置。Cursor 用 HTTP：

```json
{
  "mcpServers": {
    "personal-ontology": {
      "url": "http://127.0.0.1:8371/mcp"
    }
  }
}
```

服务停了，这个地址就没有图谱。它不是一个云端连接器。

Claude Desktop 多数安装仍使用 stdio。`ontology connect --stdio` 会打印：

```json
{
  "mcpServers": {
    "personal-ontology": {
      "command": "ontology",
      "args": ["serve", "--stdio"]
    }
  }
}
```

Codex 把下面两行放进 `~/.codex/config.toml`：

```toml
[mcp_servers.personal-ontology]
url = "http://127.0.0.1:8371/mcp"
```

## ChatGPT 做不到什么

ChatGPT 的网页版、手机 App 和自定义 GPT 访问不了你电脑上的 `127.0.0.1`。自定义 GPT 只能调用你公开在 HTTPS 上的接口。为了接上它去把个人图谱暴露到公网，和这个工具的设计相反。

ChatGPT 桌面版即使以后出现本地 MCP，也不保证和 Cursor 的导入方式相同。你这台机器上的 ChatGPT 如果没有本地 MCP 连接器，就不能把个人本体当成它的数据源。

可以做的是：在 Cursor、Claude Desktop 或 Codex 里问，然后你自己决定要不要把结论抄出去。不要把原始邮件和聊天贴进 ChatGPT。

## 证据

MCP 工具 `get_evidence` 只返回已经确认的证据。每条有：

- `source`：`gmail`、`wechat` 或示例数据
- `locator`：例如 `gmail:message/msg-gifts#attr:interests:tin-whistles`，或 `wechat:<会话>/<消息 id>`
- `snippet`：从原消息裁下来的短句，最长大约 400 字
- `supports`：它支撑的是哪个关系或哪条属性

问完“送什么礼物”，接着问“你怎么知道的”。代理应该调用 `get_evidence`，而不是复述它自己的印象。待确认提案的证据只在 `ontology review` 里，不会被 MCP 拿去当成事实。

`get_brief` 适合“这个孩子会喜欢什么”。它列出确认过的家人、兴趣、学校和活动，兴趣旁边带着 evidence id。名字对上多个人时，它会停下来让你消歧，不会把待确认的合并当成同一个人。

其他工具：`search_entities`、`get_entity`、`get_relations`、`list_events`。

## 刷新

再跑一次 `ontology extract` 就是刷新。已经见过的邮件和消息用定位去重，确认过的事实还在，拒绝过的提案不会因为同一句话再次出现。新邮件里的新推断会变成新的待确认项。

`serve --example` 用的是单独的 `example.db`，每次启动都重建，不会写进你的 `graph.db`。想用虚构数据练习确认时：

```bash
ontology --home /tmp/ontology-practice init
ontology --home /tmp/ontology-practice extract --source example
ontology --home /tmp/ontology-practice review
```

练习目录用完可以删掉。不要对默认数据目录运行 `--source example`，否则虚构家庭会和你的真实图谱混在一起。

## 给代理的技能

[skills/personal-ontology/SKILL.md](skills/personal-ontology/SKILL.md) 写了整条流程：授权、抽取、把待确认项念给你、在你明确同意之后才 `confirm`、启动服务、用证据回答。高召回、低 token 的聊天深挖（四层漏斗，以及微信 / `wechat-cli` 的坑）在 [skills/personal-ontology/deep-dive-playbook.md](skills/personal-ontology/deep-dive-playbook.md)。代理不应该自己确认身份合并或关键关系，也不应该打开 `all_keys.json`。

## 开发

需要 Python 3.11 以上。

```bash
pip install -e ".[dev]"
pytest
```

测试覆盖四件必须成立的事：`serve --example` 能回答示例问题，未确认的关系不会进入读接口，非本机绑定会被拒绝，示例问题的证据指针指回那句原文。另外还有一条真的把 MCP 服务起在 `127.0.0.1` 上再调用 `get_brief` 和 `get_evidence` 的测试。

## 命令

| 命令 | 作用 |
| --- | --- |
| `ontology init` | 创建数据目录 |
| `ontology auth gmail --client FILE` | 用你的 Desktop 客户端做只读授权 |
| `ontology auth wechat` | 检查本机 wechat-cli，不碰密钥文件 |
| `ontology extract` | 抽取。`--source gmail\|wechat\|example\|all` |
| `ontology review` | 看待确认项。加 `--json` 给程序读 |
| `ontology confirm ID` | 写入图谱 |
| `ontology reject ID` | 不写入，刷新时也不再提出 |
| `ontology reopen ID` | 把误拒的提案放回去 |
| `ontology serve` | 在 `127.0.0.1:8371` 提供 MCP。`--example` 不需要账号 |
| `ontology connect` | 打印导入地址和各客户端配置 |
