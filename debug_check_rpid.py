"""检查不同页的评论rpid是否真的不同"""
from bilibili_comment_fetcher import BilibiliCommentFetcher
import requests

# 直接测试API，不经过爬虫类
fetcher = BilibiliCommentFetcher()

# 获取视频信息
bvid = "BV1Y198BkEJL"
info = fetcher.get_video_info(bvid)
aid = info["aid"]
print(f"AID: {aid}")

# 手动爬3页，检查rpid
all_rpids = set()
all_msgs = []

for page in range(1, 6):
    resp = fetcher.session.get(
        "https://api.bilibili.com/x/v2/reply/main",
        params={"type": 1, "oid": aid, "mode": 3, "ps": 20, "pn": page},
        timeout=10
    )
    data = resp.json()
    replies = data.get("data", {}).get("replies", [])
    print(f"\n第{page}页: {len(replies)}条评论")
    
    new_rpids = 0
    for r in replies:
        rpid = r.get("rpid", 0)
        msg = r.get("content", {}).get("message", "")[:30]
        is_new = rpid not in all_rpids
        if is_new:
            new_rpids += 1
            all_rpids.add(rpid)
            all_msgs.append(msg)
    
    print(f"  其中 {new_rpids} 条是新rpid, 累计唯一rpid: {len(all_rpids)}")
    
    if new_rpids == 0:
        print("  ⚠️ 这一页全部是重复rpid！")
    
print(f"\n总计: 唯一rpid = {len(all_rpids)}")
print(f"前10条评论:")
for i, msg in enumerate(all_msgs[:10]):
    print(f"  {i+1}. {msg}")
