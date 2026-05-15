"""
测试B站评论API的不同endpoint组合，找出能爬取更多评论的API
"""
import requests
import json
import time
import hashlib
import re

MIXINS_KEY_TABLE = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
                    33, 9, 42, 19, 29, 28, 14, 37, 12, 52, 56, 7, 34, 17, 40, 55, 20, 25, 51, 38,
                    6, 13, 24, 57, 16, 4, 44, 54, 11, 48, 36, 21, 1, 60, 30, 41, 59, 39, 26, 0, 22, 61]

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com/video/BV1Y198BkEJL",
    "Origin": "https://www.bilibili.com",
})

aid = 116491961895550

tests = [
    # (endpoint, params, label)
    ("x/v2/reply", {"type": 1, "oid": aid, "pn": 1, "ps": 20, "sort": 2}, "旧API"),
    ("x/v2/reply/main", {"type": 1, "oid": aid, "mode": 3, "ps": 20}, "新main"),
    ("x/v2/reply/main", {"type": 1, "oid": aid, "mode": 2, "ps": 20}, "新main+mode=2"),
    ("x/v2/reply/wbi/main", {"type": 1, "oid": aid, "mode": 3, "ps": 20}, "WBI新"),
]

for endpoint, params, label in tests:
    try:
        url = f"https://api.bilibili.com/{endpoint}"

        # WBI签名
        if "wbi" in endpoint:
            r = s.get("https://api.bilibili.com/x/web-interface/nav").json()
            img_key = re.search(r"/([^/]+)\.", r["data"]["wbi_img"]["img_url"]).group(1)
            sub_key = re.search(r"/([^/]+)\.", r["data"]["wbi_img"]["sub_url"]).group(1)
            mk = "".join([str(MIXINS_KEY_TABLE[ord(c) % len(MIXINS_KEY_TABLE)]) for c in img_key + sub_key])[:32]
            keys = sorted(params.keys())
            q = "&".join([f"{k}={params[k]}" for k in keys])
            wts = int(time.time())
            w_rid = hashlib.md5((q + mk + str(wts)).encode()).hexdigest()
            params["wts"] = wts
            params["w_rid"] = w_rid

        resp = s.get(url, params=params, timeout=10)
        data = resp.json()
        code = data.get("code", -1)
        replies = data.get("data", {}).get("replies", [])
        msg = data.get("message", "")
        count = len(replies)

        print(f"{label:20s} | code={code:3d} | {msg:15s} | {count}条")
        if count > 0:
            first_msg = replies[0]["content"]["message"][:40]
            print(f"                    首条: {first_msg}...")

        # 如果成功，尝试爬5页
        if count > 0 and code == 0:
            total = count
            for pn in range(2, 6):
                params2 = dict(params)
                params2["pn"] = pn
                resp2 = s.get(url, params=params2, timeout=10)
                data2 = resp2.json()
                replies2 = data2.get("data", {}).get("replies", [])
                if replies2:
                    total += len(replies2)
                    print(f"                    第{pn}页: {len(replies2)}条 (累计{total})")
                else:
                    break
                time.sleep(0.3)
            print(f"                    总计: {total}条")

    except Exception as e:
        print(f"{label:20s} | ❌ {e}")

    time.sleep(0.5)
