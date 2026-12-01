"""Command line: init, auth, extract, review, confirm, serve, connect, install-skill."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from personal_ontology import __version__
from personal_ontology.bind import BindAddressError, check_bind
from personal_ontology.connect import endpoint, render
from personal_ontology.gmail_source import GmailError, authorize, fetch_messages, git_warning, parse_gmail_message
from personal_ontology.home import (
    ensure_home,
    example_db,
    graph_db,
    prepare_example_home,
    read_config,
    resolve_example_home,
    resolve_home,
    server_path,
    token_path,
    write_config,
)
from personal_ontology.ingest import ingest_corpus
from personal_ontology.skill_install import SkillInstallError, format_report, install_skill
from personal_ontology.store import Store, StoreError
from personal_ontology.wechat_source import WeChatError, check_ready, fetch_histories, parse_wechat_history


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ontology",
        description="本地优先的个人本体。安装技能、抽取、确认，然后在 127.0.0.1 上提供 MCP。",
    )
    parser.add_argument("--home", help="数据目录。默认 ~/.personal-ontology，也可用 ONTOLOGY_HOME。")
    parser.add_argument("--version", action="version", version=f"personal-ontology {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    init = sub.add_parser(
        "init",
        help="创建本地数据目录",
        description=(
            "创建本地数据目录。\n"
            "默认目录是 ~/.personal-ontology，也可以用环境变量 ONTOLOGY_HOME。\n"
            "自定义目录：ontology --home DIR init，"
            "ontology init --home DIR，或 ontology init --data-dir DIR。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    init.add_argument(
        "--home",
        "--data-dir",
        dest="init_home",
        metavar="DIR",
        help="数据目录。和全局选项 ontology --home DIR 相同。默认 ~/.personal-ontology，或 ONTOLOGY_HOME。",
    )

    install = sub.add_parser("install-skill", help="把技能文件装进 Claude Code、Codex 或 Cursor")
    install.add_argument(
        "--agent",
        choices=("claude", "codex", "cursor", "all", "auto"),
        default="auto",
        help=(
            "auto（默认）：只写入已经存在的配置目录。"
            "全局看 ~/.claude、~/.codex、~/.cursor；"
            "项目看 .claude、.agents、.cursor。"
            "一个都没有时只打印说明。all 会创建全部位置。"
        ),
    )
    install.add_argument(
        "--scope",
        choices=("global", "project"),
        default="global",
        help="global 写入家目录（默认）。project 写入当前目录或 --project-dir。",
    )
    install.add_argument(
        "--project-dir",
        type=Path,
        help="--scope project 的项目根目录。默认是当前目录。",
    )
    install.add_argument(
        "--force",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "覆盖技能目录里的 SKILL.md 和 deep-dive-playbook.md。默认覆盖。"
            "--no-force 保留已有文件。不会删除同目录里的其他文件，也不会顺着符号链接改仓库。"
        ),
    )

    auth = sub.add_parser("auth", help="授权一个只读来源")
    auth_sub = auth.add_subparsers(dest="provider", required=True)
    gmail = auth_sub.add_parser("gmail", help="用你自己的 Desktop OAuth 客户端授权 Gmail 只读")
    gmail.add_argument("--client", required=True, help="Google Cloud Desktop OAuth 客户端 JSON 的路径")
    auth_sub.add_parser("wechat", help="检查本机 wechat-cli 是否可用")

    extract = sub.add_parser("extract", help="只读抽取候选人、组织、事件和关系")
    extract.add_argument("--source", choices=("all", "gmail", "wechat", "example"), default="all")
    extract.add_argument("--limit", type=int, default=40, help="每个来源最多读取的会话或邮件数")

    review = sub.add_parser("review", help="查看待确认的合并和关键关系")
    review.add_argument("--json", action="store_true")
    review.add_argument("--kind", choices=("merge", "relation", "attribute", "entity"))
    review.add_argument("--status", default="pending", choices=("pending", "confirmed", "rejected"))

    confirm = sub.add_parser("confirm", help="确认一条待定提案，它才会进入图谱")
    confirm.add_argument("proposal_id")
    reject = sub.add_parser("reject", help="拒绝一条提案。它不会进入图谱，刷新时也不会再次出现。")
    reject.add_argument("proposal_id")
    reopen = sub.add_parser("reopen", help="把误拒的提案放回待确认")
    reopen.add_argument("proposal_id")

    serve = sub.add_parser("serve", help="在本机启动 MCP 服务")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8371)
    serve.add_argument(
        "--example",
        action="store_true",
        help=(
            "提供虚构的 Marlow 一家，不需要任何账号。"
            "未传 --home 时写入缓存目录（$XDG_CACHE_HOME/personal-ontology/example"
            " 或 ~/.cache/personal-ontology/example），不会创建 ~/.personal-ontology。"
        ),
    )
    serve.add_argument("--stdio", action="store_true", help="用 stdio 而不是 HTTP，供 Claude Desktop 使用")
    serve.add_argument(
        "--allow-remote",
        action="store_true",
        help="允许绑定一个明确的网卡地址。仍然拒绝 0.0.0.0。",
    )
    serve.add_argument("--self-check", action="store_true", help="加载示例并跑一遍礼物问题，然后退出")

    connect = sub.add_parser("connect", help="打印可粘贴的导入地址和 MCP 配置")
    connect.add_argument("--port", type=int)
    connect.add_argument("--host", default="127.0.0.1")
    connect.add_argument("--example", action="store_true")
    connect.add_argument("--stdio", action="store_true")

    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except (StoreError, GmailError, WeChatError, BindAddressError, SkillInstallError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    if args.cmd == "serve" and args.self_check:
        return _self_check()
    if args.cmd == "install-skill":
        return _install_skill(args)
    if args.cmd == "init":
        return _init(resolve_home(args.init_home or args.home))
    if args.cmd == "serve" and args.example:
        return _serve(resolve_example_home(args.home), args)
    if args.cmd == "connect":
        return _connect(args)
    home = resolve_home(args.home)
    if args.cmd == "auth":
        ensure_home(home)
        if args.provider == "gmail":
            return _auth_gmail(home, Path(args.client).expanduser())
        return _auth_wechat()
    if args.cmd == "extract":
        ensure_home(home)
        return _extract(home, args.source, args.limit)
    if args.cmd == "review":
        ensure_home(home)
        return _review(home, as_json=args.json, kind=args.kind, status=args.status)
    if args.cmd == "confirm":
        ensure_home(home)
        return _decide(home, args.proposal_id, "confirm")
    if args.cmd == "reject":
        ensure_home(home)
        return _decide(home, args.proposal_id, "reject")
    if args.cmd == "reopen":
        ensure_home(home)
        return _decide(home, args.proposal_id, "reopen")
    if args.cmd == "serve":
        return _serve(home, args)
    return 2


def _install_skill(args: argparse.Namespace) -> int:
    report = install_skill(
        agent=args.agent,
        scope=args.scope,
        project_dir=args.project_dir,
        force=args.force,
    )
    print(format_report(report), end="")
    return 0


def _init(home: Path) -> int:
    ensure_home(home)
    print(f"数据目录：{home}")
    print("下一步：ontology auth gmail --client <你的 Desktop OAuth JSON>")
    print("      ontology auth wechat")
    print("不想授权也可以先看示例：ontology serve --example")
    return 0


def _auth_gmail(home: Path, client: Path) -> int:
    warning = git_warning(client.resolve())
    if warning:
        print(warning, file=sys.stderr)
    authorize(client.resolve(), token_path(home))
    config = read_config(home)
    config["gmail_client_path"] = str(client.resolve())
    write_config(home, config)
    print("Gmail 已授权，范围只有 gmail.readonly。令牌保存在本地数据目录，不会写入仓库。")
    return 0


def _auth_wechat() -> int:
    count = check_ready()
    print(f"wechat-cli 可用，能看到 {count} 个会话（只读检查，未保存正文）。")
    print("没有读取 all_keys.json。")
    return 0


def _extract(home: Path, source: str, limit: int) -> int:
    store = Store(graph_db(home))
    try:
        if source == "example":
            from personal_ontology.example import fixture_records

            stats = ingest_corpus(store, fixture_records())
            print(
                "已把虚构的 Marlow 一家抽进当前数据目录。这不是你的邮件。"
                "练习完可以删掉这个 --home。关键关系和身份合并仍是待确认。"
            )
            print(f"记录 {stats['records']}，新提案约 {stats['proposals']}，待合并 {stats['merges']}。")
            print("接着运行 ontology review。")
            return 0
        ran = False
        if source in {"all", "gmail"}:
            try:
                stats = _extract_gmail(home, store, limit)
            except GmailError:
                if source == "gmail":
                    raise
                print("跳过 Gmail：尚未授权。", file=sys.stderr)
            else:
                ran = True
                print(f"Gmail：读取 {stats['records']} 封邮件的头和摘要，新提案约 {stats['proposals']}。")
        if source in {"all", "wechat"}:
            try:
                stats = _extract_wechat(store, limit)
            except WeChatError:
                if source == "wechat":
                    raise
                print("跳过微信：wechat-cli 不可用。", file=sys.stderr)
            else:
                ran = True
                print(f"微信：读取 {stats['records']} 条消息，新提案约 {stats['proposals']}。")
        if not ran:
            print("没有可用的来源。先 ontology auth gmail 或 ontology auth wechat。", file=sys.stderr)
            return 2
        pending = len(store.list_proposals("pending"))
        print(f"待确认 {pending} 条。运行 ontology review。MCP 还看不到这些未确认的关键关系。")
        return 0
    finally:
        store.close()


def _extract_gmail(home: Path, store: Store, limit: int) -> dict:
    self_email, messages = fetch_messages(token_path(home), limit)
    if self_email:
        config = read_config(home)
        config["self_email"] = self_email
        write_config(home, config)
    records = [parse_gmail_message(message) for message in messages]
    stats = ingest_corpus(store, records)
    if self_email:
        found = store.by_identifier("email", self_email.lower())
        if found:
            attributes = store.attributes_of(found["id"])
            attributes["self"] = True
            store.update_attributes(found["id"], attributes)
    return stats


def _extract_wechat(store: Store, limit: int) -> dict:
    histories = fetch_histories(session_limit=limit, message_limit=limit)
    records = []
    for history in histories:
        records.extend(parse_wechat_history(history))
    return ingest_corpus(store, records)


def _review(home: Path, *, as_json: bool, kind: str | None, status: str) -> int:
    store = Store(graph_db(home))
    try:
        proposals = store.list_proposals(status, kind)
    finally:
        store.close()
    if as_json:
        print(json.dumps({"proposals": proposals}, ensure_ascii=False, indent=2))
        return 0
    if not proposals:
        print(f"没有状态为 {status} 的提案。")
        return 0
    print(f"{status} {len(proposals)} 条。未确认的不会进入 MCP。\n")
    for proposal in proposals:
        evidence = proposal.get("evidence") or {}
        print(f"[{proposal['kind']}] {proposal['id']}  置信度 {proposal['confidence']}")
        print(f"  {_summary(proposal)}")
        print(f"  {proposal['reason']}")
        if evidence:
            print(f"  证据 {evidence.get('locator')}")
            print(f"  “{evidence.get('snippet')}”")
        print()
    print("确认：ontology confirm <id>")
    print("拒绝：ontology reject <id>")
    return 0


def _summary(proposal: dict) -> str:
    payload = proposal["payload"]
    kind = proposal["kind"]
    if kind == "merge":
        return f"合并身份？“{payload['left_name']}” 和 “{payload['right_name']}” 可能是同一个人"
    if kind == "relation":
        return f"关键关系？{payload['source_name']} —{payload['type']}→ {payload['target_name']}"
    if kind == "attribute":
        return f"属性？{payload.get('entity_name')} 的 {payload['key']} = {payload['value']}"
    return proposal["id"]


def _decide(home: Path, proposal_id: str, action: str) -> int:
    store = Store(graph_db(home))
    try:
        if action == "confirm":
            proposal = store.confirm(proposal_id)
            print(f"已确认，并写入图谱：{_summary(proposal)}")
        elif action == "reject":
            proposal = store.reject(proposal_id)
            print(f"已拒绝，不会进入图谱：{_summary(proposal)}")
        else:
            proposal = store.reopen(proposal_id)
            print(f"已放回待确认：{_summary(proposal)}")
    finally:
        store.close()
    return 0


def _serve(home: Path, args: argparse.Namespace) -> int:
    host = check_bind(args.host, allow_remote=args.allow_remote)
    if args.example:
        # Example mode must not call ensure_home: that writes an empty
        # config.json. With no explicit --home, `home` is the example cache.
        prepare_example_home(home)
        path = example_db(home)
        if path.exists():
            path.unlink()
        from personal_ontology.example import load_example_store

        store = load_example_store(path, confirm_demo=True)
        mode = "example"
    else:
        ensure_home(home)
        path = graph_db(home)
        if not path.exists():
            print("还没有图谱。先 ontology init && ontology extract，或 ontology serve --example。", file=sys.stderr)
            return 2
        store = Store(path)
        mode = "personal"
    banner = render(host=host, port=args.port, example=args.example, stdio=args.stdio)
    _write_server(home, host, args.port, args.example)
    stream = sys.stderr if args.stdio else sys.stdout
    print(banner, file=stream)
    from personal_ontology.graph_api import GraphAPI
    from personal_ontology.mcp_server import build_server

    server = build_server(GraphAPI(store), mode=mode, mcp_url=endpoint(host, args.port))
    if args.stdio:
        server.run(transport="stdio")
    else:
        server.run(
            transport="streamable-http",
            host=host,
            port=args.port,
            streamable_http_path="/mcp",
            json_response=True,
            stateless_http=True,
        )
    return 0


def _write_server(home: Path, host: str, port: int, example: bool) -> None:
    payload = {
        "url": endpoint(host, port),
        "host": host,
        "port": port,
        "example": example,
    }
    path = server_path(home)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _connect(args: argparse.Namespace) -> int:
    host = args.host
    port = args.port or 8371
    example = args.example
    if args.port is None:
        saved = _read_server_record(args)
        if saved:
            host = saved.get("host", host)
            port = saved.get("port", port)
            example = saved.get("example", example) or example
    print(render(host=host, port=port, example=example, stdio=args.stdio))
    return 0


def _read_server_record(args: argparse.Namespace) -> dict | None:
    """Find the server.json written by the matching ``serve`` process.

    ``connect --example`` reads the example directory (the cache, unless
    ``--home`` was passed). A plain ``connect`` prefers the personal data
    directory, then the example cache, and does not create either one.
    """
    if args.example:
        candidates = [resolve_example_home(args.home)]
    elif args.home:
        candidates = [resolve_home(args.home)]
    else:
        candidates = [resolve_home(None), resolve_example_home(None)]
    for candidate in candidates:
        path = server_path(candidate)
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def _self_check() -> int:
    import tempfile

    from personal_ontology.example import load_example_store
    from personal_ontology.graph_api import GraphAPI

    with tempfile.TemporaryDirectory(prefix="ontology-example-") as tmp:
        store = load_example_store(Path(tmp) / "example.db", confirm_demo=True)
        try:
            api = GraphAPI(store)
            result = api.sample_gift_query()
            problems = api.validate_sample(result)
        finally:
            store.close()
    payload = {"ok": not problems, "problems": problems, **result}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
