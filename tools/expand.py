"""把 ini 模板展开成测试用 Mihomo 配置，所有组的出口都是 REJECT。
用法：python tools/expand.py 模板.ini 输出.json 规则目录... [--device 设备规则.yaml]
规则文件按文件名在给出的目录里找，不联网。"""
import json, sys
from pathlib import Path
import yaml


def expand(ini, dirs, device=None):
    rules = list(yaml.safe_load(Path(device).read_text(encoding="utf-8"))["rules"]) if device else []
    groups = []
    for line in Path(ini).read_text(encoding="utf-8").splitlines():
        if line.startswith("custom_proxy_group="):
            groups.append(line[19:].split("`")[0])
        if not line.startswith("ruleset="):
            continue
        to, body = line[8:].split(",", 1)
        if body == "[]FINAL":
            rules.append(f"MATCH,{to}")
        elif body.startswith("[]"):
            parts = body[2:].split(",")
            rules.append(",".join([*parts[:2], to, *parts[2:]]))
        else:
            kind, url = body.rsplit(",", 1)[0].split(":", 1)
            name = url.rsplit("/", 1)[1]
            file = next(Path(d) / name for d in dirs if (Path(d) / name).exists())
            for x in yaml.safe_load(file.read_text(encoding="utf-8"))["payload"]:
                if kind == "clash-domain":
                    rules.append(f"DOMAIN-SUFFIX,{x[2:]},{to}" if x.startswith("+.") else f"DOMAIN,{x},{to}")
                else:
                    parts = x.split(",")
                    rules.append(",".join([*parts[:2], to, *parts[2:]]))
    return {"mode": "rule", "log-level": "info", "ipv6": False, "allow-lan": False, "geodata-mode": True,
            "geo-auto-update": False, "dns": {"enable": False},
            "proxy-groups": [{"name": g, "type": "select", "proxies": ["REJECT"]} for g in groups], "rules": rules}


if __name__ == "__main__":
    args = sys.argv[1:]
    device = args.pop(args.index("--device") + 1) if "--device" in args else None
    args = [a for a in args if a != "--device"]
    Path(args[1]).write_text(json.dumps(expand(args[0], args[2:], device), ensure_ascii=False), encoding="utf-8")
