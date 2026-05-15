"""
测试B站WBI签名新版API - 能否获取全部评论
"""
import re
import hashlib
import requests
import time

# WBI密钥映射表
mixins_key_table = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
                    33, 9, 42, 19, 29, 28, 14, 37, 12, 52, 56, 7, 34, 17, 40, 55, 20, 25, 51, 38,
                    6, 13, 24, 57, 16, 4, 44, 54, 11, 48, 36, 21, 1, 60, 30, 41, 59, 39, 26, 0, 22, 61]

def get_mixins_key():
    """从B站主页获取mixins key"""
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com"})
    r = s.get("https://api.bilibili.com/x/web-interface/nav").json()
    img_url = r["data"]["wbi_img"]["img_url"]
    sub_url = r["data"]["wbi_img"]["sub_url"]
    img_key = re.search(r'/([^/]+)\.', img_url).group(1)
    sub_key = re.search(r'/([^/]+)\.', sub_url).group(1)
    mixins_key = ''.join([str(mixins_key_table[ord(c) % len(mixins_key_table)]) for c in img_key + sub_key])[:32]
    return mixins_key

def sign_wbi(params, mixins_key):
    """给参数加WBI签名"""
    keys = sorted(params.keys())
    sorted_params = {k: params[k] for k in keys}
    query = "&".join([f"{k}={sorted_params[k]}" for k in keys])
    sign_str = query + mixins_key
    wts = int(time.time())
    sign = hashlib.md5((sign_str + str(wts)).encode()).hexdigest()
    sorted_params["wts"] = wts
    sorted_params["w_rid"] = sign
    return sorted_params

# ====== 测试 ======
print("1. 获取mixins key...")
mixins_key = get_mixins_key()
print(f"   mixins_key: {mixins_key[:16]}...")

print("\n2. 获取视频信息...")
bvid = "BV1Mx5T6zERK"
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com"})
r = s.get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").json()
aid = r["data"]["aid"]
title = r["data"]["title"]
print(f"   标题: {title}")
print(f"   aid: {aid}")
print(f"   页面显示评论数: {r['data']['stat']['reply']}")

print("\n3. 测试新版WBI API分页...")
mode = 2  # 2=按时间排序（能获取更多）
# 第一页
params = {"type": 1, "oid": aid, "mode": mode, "ps": 20}
params_signed = sign_wbi(params, mixins_key)
r2 = s.get("https://api.bilibili.com/x/v2/reply/wbi/main", params=params_signed).json()
print(f"   第一页 code: {r2.get('code')} ({r2.get('message','')})")
if r2.get("data") and r2["data"].get("replies"):
    repls = r2["data"]["replies"]
    print(f"   第一页返回: {len(repls)} 条")
    print(f"   总评论: {r2['data']['cursor']['all_count']}")
    for i, rpl in enumerate(repls[:3], 1):
        print(f"     {i}. {rpl['content']['message'][:60]}")
    
    # 后续页
    for page in range(2, 11):
        next_offset = r2["data"]["cursor"].get("next_offset", 0)
        pagination = r2["data"]["cursor"].get("pagination", {}).get("next", "cursor")
        if not next_offset:
            print(f"   第{page}页: 没有更多了")
            break
        params2 = {
            "type": 1, "oid": aid, "mode": mode, "ps": 20,
            "cursor": next_offset, "pagination": pagination
        }
        params2_signed = sign_wbi(params2, mixins_key)
        r2 = s.get("https://api.bilibili.com/x/v2/reply/wbi/main", params=params2_signed).json()
        if not r2.get("data") or not r2["data"].get("replies"):
            print(f"   第{page}页: 0条")
            break
        repls = r2["data"]["replies"]
        print(f"   第{page}页返回: {len(repls)} 条")
        time.sleep(0.3)
else:
    print(f"   错误: {r2}")
