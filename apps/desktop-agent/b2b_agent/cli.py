import argparse
import importlib
import json
import sys

from b2b_agent.adapters import MockWeChatAdapter, WxautoX4Adapter


def main() -> None:
    parser = argparse.ArgumentParser(description="AI B2B 本地微信协同程序")
    parser.add_argument("--adapter", choices=["mock", "wxautox4"], default="mock")
    parser.add_argument("command", choices=["health", "groups", "selftest"])
    args = parser.parse_args()

    adapter = MockWeChatAdapter() if args.adapter == "mock" else WxautoX4Adapter()
    if args.command == "health":
        health = adapter.health()
        print(
            json.dumps(
                {
                    "online": health.online,
                    "adapter": health.adapter,
                    "version": health.version,
                    "detail": health.detail,
                    "checked_at": health.checked_at.isoformat(),
                },
                ensure_ascii=False,
            )
        )
        return
    if args.command == "groups":
        print(
            json.dumps(
                [group.__dict__ for group in adapter.list_visible_groups()],
                ensure_ascii=False,
            )
        )
        return
    try:
        if args.adapter == "wxautox4":
            importlib.import_module("wxautox4")
        result = adapter.send_text("mock-group-supplier-demo", "合成自检消息")
        print(json.dumps(result.__dict__, ensure_ascii=False))
    except Exception as exc:
        print(f"自检被安全门禁阻止：{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
