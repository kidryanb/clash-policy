"""汇总 compare.py 的结果：python tools/report.py out.json"""
import collections, json, sys
sys.stdout.reconfigure(encoding="utf-8")
H, M, Y, G = "🚀 手动选择", "🌎 国外媒体", "🍎 系统服务", "🎮 游戏联机"
MERGED = {"🎮 NS2 下载": "🎮 游戏下载", "🛍️ NS2 商店": "🎮 平台商店", "🎮 NS2 联机": G, "🎮 COD": G, "💬 即时通讯": H,
          "🌐 社交媒体": H, "🛒 国外电商": H, "📢 谷歌FCM": H, "🍎 苹果服务": Y, "Ⓜ️ 微软服务": Y, "🚀 测速工具": Y,
          "📹 YouTube": M, "🎥 AppleTV+": M, "🎥 HBO": M, "🎥 PrimeVideo": M, "🎥 Emby": M, "🎻 Spotify": M}
d = json.load(open(sys.argv[1], encoding="utf-8"))
old, new, diff, same, merged = d["old"], d["new"], collections.defaultdict(list), 0, 0
for k in sorted(set(old) | set(new)):
    a, b = old.get(k, ["无记录"])[0], new.get(k, ["无记录"])[0]
    if a == b: same += 1
    elif MERGED.get(a) == b: merged += 1
    else: diff[a, b].append(k)
print("完全相同", same, "按合并表变化", merged, "其他差异", sum(map(len, diff.values())))
for (a, b), v in sorted(diff.items(), key=lambda x: -len(x[1])):
    print(f"{a} -> {b}: {len(v)}", "; ".join(v))
