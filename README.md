# clash-policy

一张总表 `policy.yaml` 管策略组、规则顺序和选节点要求，由 `build.py` 生成其余文件。**目前是草稿，还没有接入任何线上配置。**

| 路径 | 用途 |
| --- | --- |
| `policy.yaml` | 总表，只改这里 |
| `rules/` | 自己维护的规则：下载、商店、联机、Claude |
| `home/device-rules.example.yaml` | NS2、COD 设备规则示例。真实 IP 只放家里 |
| `dist/home.ini` | 生成的家用模板 |
| `dist/picker-groups.json` | 生成的 node-picker 分组，两个服务分开 |
| `tools/` | 新旧规则对比，只在隔离的测试内核里运行 |

## 修改

改 `policy.yaml` 或 `rules/`，运行 `python build.py`，再运行 `python build.py --check`。

## 上游

直接引用 Aethersailor 仓库 main 分支的 6 个规则文件，更新自动生效，不需要同步仓库。自己的规则排在上游名单前面，上游新增域名不会覆盖它们。模板写法的改进需手动挑选；地区匹配已采用 2026-12-24 版本。

## 接入前

1. 核对家里 OpenClash 的实际配置和自定义规则，确认是否开启“绕过中国大陆 IP”。
2. 确认订阅转换服务能读取 `own_base` 下的规则文件。
3. 停两个 node-picker，备份配置和 `state.json`，换模板，再换 `node-picker-gh` 的分组表，核对 `--groups` 后启动。`node-picker` 只管 ChatGPT，分组不变。
4. 观察几天后再处理 VPS。VPS 的 Docker 组、测速入口和脚本依赖的组名要保留，不能直接套用家用模板。
