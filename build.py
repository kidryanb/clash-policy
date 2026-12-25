"""由 policy.yaml 生成家用模板和 node-picker 分组。用法：python build.py [--check]"""
import json, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).parent
SECTIONS = ["局域网", "设备例外", "精确规则", "通用分类", "国内直连", "兜底"]


def check(p):
    names = [g["name"] for g in p["groups"] + p["base_groups"]]
    errors = [f"重名：{n}" for n in set(names) if names.count(n) > 1]
    for g in p["groups"] + p["base_groups"]:
        errors += [f"{g['name']} 引用了不存在的组 {o}" for o in g.get("options", []) if o not in names and o != "DIRECT"]
    filters = {g["name"] for g in p["base_groups"] if g.get("filter")}
    errors += [f"{g['name']} 的 only 必须是带筛选的地区组" for g in p["groups"] if "only" in g and g["only"] not in filters]
    if [s["section"] for s in p["rules"]] != SECTIONS:
        errors.append("规则段的名称或顺序不对")
    items = [i for s in p["rules"] for i in s["items"]]
    errors += [f"规则指向不存在的组：{i}" for i in items if i["to"] not in names]
    used = {i["to"] for i in items} | {o for g in p["groups"] for o in g["options"]}
    errors += [f"没有流量会进入：{g['name']}" for g in p["groups"] if g["name"] not in used]
    if [n for n, i in enumerate(items) if i.get("final")] != [len(items) - 1]:
        errors.append("兜底规则必须有且只有一条，并放在最后")
    own = [i["own"] for i in items if "own" in i]
    files = sorted(f.stem for f in (ROOT / "rules").glob("*.yaml"))
    if sorted(own) != files:
        errors.append(f"规则文件和总表不一致：{own} / {files}")
    if not own.index("download") < own.index("online") > own.index("store"):
        errors.append("下载和商店规则必须在联机之前")
    key = lambda k, v: next(n for n, i in enumerate(items) if i.get(k) == v)
    if key("geosite", "category-game-platforms-download") > key("own", "online"):
        errors.append("平台下载必须在联机之前，否则 Xbox 下载会走联机")
    if max(key("own", o) for o in own) > min(key("upstream", u) for u in ("Custom_Direct_Domain", "Custom_Proxy_Domain")):
        errors.append("自己的规则必须在上游直连和代理名单之前")
    links = {g["name"]: g.get("options", []) for g in p["groups"]}
    def loop(n, seen):
        return n in seen or any(loop(o, seen | {n}) for o in links.get(n, []))
    errors += [f"策略组循环引用：{n}" for n in links if loop(n, frozenset())]
    return errors


def ini(p):
    filters = {g["name"]: g.get("filter") for g in p["base_groups"]}
    out = [";由 policy.yaml 生成，不要手改", "[custom]"]
    for s in p["rules"]:
        out.append(f";{s['section']}" + (f"：{s['note']}" if "note" in s else ""))
        for i in s["items"]:
            kind = "clash-domain" if i.get("format") == "domain" else "clash-classic"
            if "own" in i:
                body = f"clash-classic:{p['own_base']}{i['own']}.yaml,{p['refresh']}"
            elif "upstream" in i:
                body = f"{kind}:{p['upstream_base']}{i['upstream']}.yaml,{p['refresh']}"
            elif "geosite" in i:
                body = f"[]GEOSITE,{i['geosite']}"
            elif "geoip" in i:
                body = f"[]GEOIP,{i['geoip']},no-resolve"
            else:
                body = "[]FINAL"
            out.append(f"ruleset={i['to']},{body}")
    for g in p["groups"]:
        out.append("custom_proxy_group=" + "`".join([g["name"], "select", *("[]" + o for o in g["options"]), filters[g["only"]] if "only" in g else ".*"]))
    for g in p["base_groups"]:
        tail = [g["filter"]] if "filter" in g else ["[]" + o for o in g["options"]]
        if g["type"] == "url-test":
            tail += [g["url"], str(g["interval"])]
        out.append("custom_proxy_group=" + "`".join([g["name"], g["type"], *tail]))
    out += ["enable_rule_generator=true", "overwrite_original_rules=true"]  # 用本模板的规则，丢弃机场自带规则
    return "\n".join(out) + "\n"


def picker(p):
    """按服务分开：ChatGPT 由 node-picker 单独管，其余由 node-picker-gh 管。"""
    out = {"node-picker": {}, "node-picker-gh": {}}
    for g in p["groups"] + p["base_groups"]:
        if g.get("pick"):
            conf = dict(g["pick"])
            out[conf.pop("service", "node-picker-gh")][g["name"]] = conf
    return json.dumps(out, ensure_ascii=False, indent=2) + "\n"


def main():
    p = yaml.safe_load((ROOT / "policy.yaml").read_text(encoding="utf-8"))
    errors = check(p)
    made = {} if errors else {"home.ini": ini(p), "picker-groups.json": picker(p)}
    for name, text in made.items():
        f = ROOT / "dist" / name
        if "--check" not in sys.argv:
            f.write_text(text, encoding="utf-8", newline="\n")
        elif not f.exists() or f.read_text(encoding="utf-8") != text:
            errors.append(f"dist/{name} 不是最新，请运行 build.py")
    sys.exit("\n".join(errors) if errors else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
