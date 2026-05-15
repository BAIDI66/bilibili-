"""
测试扫码登录后的Cookie是否能用来爬取更多评论
尝试几种API组合：
1. 旧API (x/v2/reply) + Cookie
2. 旧API (x/v2/reply) + Cookie + WBI签名
3. 新API (x/v2/reply/wbi/main) + Cookie + WBI
"""
from bilibili_comment_fetcher import BilibiliCommentFetcher, get_mixins_key, sign_wbi
import time

f = BilibiliCommentFetcher()

print("📱 正在生成二维码...")
qr = f.login_by_qrcode()
print(f"   Key: {qr['qrcode_key']}")
print("请用B站App扫码...")

for i in range(120):
    result = f.check_qrcode_login(qr['qrcode_key'])
    if result['status'] == 'success':
        cookies = dict(f.session.cookies)
        cookie_str = '; '.join([f'{k}={v}' for k, v in cookies.items()])
        f.set_cookie(cookie_str)
        print(f"✅ 登录成功! Cookie字段: {list(cookies.keys())}")
        break
    elif result['status'] == 'scanning':
        if i % 5 == 0:
            print(f"⏳ 等待扫码 ({i}s)...")
    elif result['status'] == 'expired':
        print("❌ 二维码过期")
        exit()
    time.sleep(1)

# 测试三种API
bvid = 'BV1Y198BkEJL'
video = f.get_video_info(bvid)
aid = video['aid']
title = video['title']
print(f"\n🎬 视频: {title}")
print(f"📊 评论总数: {video['stat']['reply']}")

# ========== 1. 旧API (无WBI) + Cookie ==========
print("\n=== 1. 旧API x/v2/reply + Cookie ===")
all_1 = []
for page in range(1, 21):
    try:
        resp = f.session.get(
            "https://api.bilibili.com/x/v2/reply",
            params={"type": 1, "oid": aid, "pn": page, "ps": 20, "sort": 2},
            timeout=10,
        )
        data = resp.json()
        if data.get("code") == 0:
            replies = data.get("data", {}).get("replies", [])
            if replies:
                all_1.extend(replies)
                print(f"   第{page}页: {len(replies)}条 (累计{len(all_1)})")
                time.sleep(0.3)
            else:
                print(f"   第{page}页: 空, 停")
                break
        else:
            print(f"   ❌ code={data['code']} {data.get('message','')}")
            if page == 1:
                break
    except Exception as e:
        print(f"   ❌ 异常: {e}")
        break

# ========== 2. 旧API + WBI + Cookie ==========
print("\n=== 2. 旧API x/v2/reply + WBI + Cookie ===")
all_2 = []
for page in range(1, 6):
    try:
        key = get_mixins_key()
        params = {"type": 1, "oid": aid, "pn": page, "ps": 20, "sort": 2}
        signed = sign_wbi(params, key)
        resp = f.session.get(
            "https://api.bilibili.com/x/v2/reply",
            params=signed,
            timeout=10,
        )
        data = resp.json()
        if data.get("code") == 0:
            replies = data.get("data", {}).get("replies", [])
            if replies:
                all_2.extend(replies)
                print(f"   第{page}页: {len(replies)}条 (累计{len(all_2)})")
                time.sleep(0.3)
            else:
                break
        else:
            print(f"   ❌ code={data['code']} {data.get('message','')}")
            break
    except Exception as e:
        print(f"   ❌ 异常: {e}")
        break

# ========== 3. 旧API + Cookie (mode=3热度排序) ==========
print("\n=== 3. 旧API x/v2/reply + Cookie + mode=3 ===")
all_3 = []
for page in range(1, 21):
    try:
        resp = f.session.get(
            "https://api.bilibili.com/x/v2/reply",
            params={"type": 1, "oid": aid, "pn": page, "ps": 20, "sort": 3},
            timeout=10,
        )
        data = resp.json()
        if data.get("code") == 0:
            replies = data.get("data", {}).get("replies", [])
            if replies:
                all_3.extend(replies)
                print(f"   第{page}页: {len(replies)}条 (累计{len(all_3)})")
                time.sleep(0.3)
            else:
                print(f"   第{page}页: 空, 停")
                break
        else:
            print(f"   ❌ code={data['code']} {data.get('message','')}")
            if page == 1:
                break
    except Exception as e:
        print(f"   ❌ 异常: {e}")
        break

print(f"\n{'='*50}")
print(f"📊 测试结果:")
print(f"  旧API+sort=2: {len(all_1)}条评论")
print(f"  旧API+WBI+sort=2: {len(all_2)}条评论")
print(f"  旧API+sort=3: {len(all_3)}条评论")
print(f"{'='*50}")
