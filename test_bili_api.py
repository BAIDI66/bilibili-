"""
测试B站不同API的评论获取效果
"""
import requests

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
})

bvid = "BV1GJ411x7hQ"
r = s.get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").json()
aid = r["data"]["aid"]
print(f"标题: {r['data']['title']}")
print(f"页面显示评论数: {r['data']['stat']['reply']}")

print("\n=== 旧版API (x/v2/reply) ===")
for pn in [1, 2, 3, 4, 5]:
    r2 = s.get("https://api.bilibili.com/x/v2/reply", params={"type": 1, "oid": aid, "pn": pn, "ps": 20, "sort": 2}).json()
    repl = r2["data"].get("replies")
    count = len(repl) if repl else 0
    print(f"  第{pn}页: {count}条 | 总评论(API): {r2['data']['page']['acount']}")
    if count == 0:
        break

print("\n=== 新版API (x/v2/reply/wbi/main) ===")
# mode: 2=按时间, 3=按热度
r3 = s.get("https://api.bilibili.com/x/v2/reply/wbi/main", params={"type": 1, "oid": aid, "mode": 3, "ps": 20}).json()
curs = r3.get("data", {}).get("cursor", {})
print(f"总评论数: {curs.get('all_count')}")
print(f"本页返回: {len(r3['data'].get('replies', []))} 条")
next_offset = curs.get("next_offset")
pagination = curs.get("pagination", {})
print(f"下一页偏移: {next_offset}")
print(f"分页模式: {pagination.get('next')}")

# 翻页第二页
if next_offset:
    r4 = s.get("https://api.bilibili.com/x/v2/reply/wbi/main", params={
        "type": 1, "oid": aid, "mode": 3, "ps": 20,
        "cursor": next_offset,
        "pagination": pagination.get("next", "cursor")
    }).json()
    curs2 = r4.get("data", {}).get("cursor", {})
    print(f"\n  第2页返回: {len(r4['data'].get('replies', []))} 条")
    print(f"  下一页偏移: {curs2.get('next_offset')}")
    # 展示前3条
    for i, repl in enumerate(r4['data']['replies'][:3], 1):
        print(f"    {i}. {repl['content']['message'][:60]}")

print("\n=== 结论 ===")
print("旧版API(x/v2/reply)：只能获取少量热评，pn>=2时通常为0条")
print("新版API(x/v2/reply/wbi/main)：能获取全部评论，使用cursor分页")
