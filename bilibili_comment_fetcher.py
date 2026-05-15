"""
B站评论爬取模块
支持：
1. 旧版API（x/v2/reply, 限3条）
2. 新版Main API（x/v2/reply/main, 可爬全部评论，无需Cookie）
3. WBI签名API（x/v2/reply/wbi/main, 需Cookie）
4. 扫码登录（自动获取Cookie）
"""

import re
import json
import time
import hashlib
import requests


# WBI密钥映射表（B站前端JS固定）
MIXINS_KEY_TABLE = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
                    33, 9, 42, 19, 29, 28, 14, 37, 12, 52, 56, 7, 34, 17, 40, 55, 20, 25, 51, 38,
                    6, 13, 24, 57, 16, 4, 44, 54, 11, 48, 36, 21, 1, 60, 30, 41, 59, 39, 26, 0, 22, 61]


def get_mixins_key() -> str:
    """从B站接口获取WBI签名所需的mixins key"""
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com"})
    r = s.get("https://api.bilibili.com/x/web-interface/nav").json()
    img_url = r["data"]["wbi_img"]["img_url"]
    sub_url = r["data"]["wbi_img"]["sub_url"]
    img_key = re.search(r'/([^/]+)\.', img_url).group(1)
    sub_key = re.search(r'/([^/]+)\.', sub_url).group(1)
    mixins_key = ''.join([str(MIXINS_KEY_TABLE[ord(c) % len(MIXINS_KEY_TABLE)]) for c in img_key + sub_key])[:32]
    return mixins_key


def sign_wbi(params: dict, mixins_key: str) -> dict:
    """给参数添加WBI签名"""
    keys = sorted(params.keys())
    sorted_params = {k: params[k] for k in keys}
    query = "&".join([f"{k}={sorted_params[k]}" for k in keys])
    sign_str = query + mixins_key
    wts = int(time.time())
    sign = hashlib.md5((sign_str + str(wts)).encode()).hexdigest()
    sorted_params["wts"] = wts
    sorted_params["w_rid"] = sign
    return sorted_params


class BilibiliCommentFetcher:
    """B站评论爬取器"""

    def __init__(self, cookie: str = None):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.bilibili.com",
        })
        self.cookie = cookie
        if cookie:
            self.session.headers["Cookie"] = cookie
        self._mixins_key = None

    @property
    def mixins_key(self):
        if not self._mixins_key:
            # 使用当前Session（带Cookie）获取WBI key
            try:
                r = self.session.get("https://api.bilibili.com/x/web-interface/nav").json()
                img_url = r["data"]["wbi_img"]["img_url"]
                sub_url = r["data"]["wbi_img"]["sub_url"]
                img_key = re.search(r'/([^/]+)\.', img_url).group(1)
                sub_key = re.search(r'/([^/]+)\.', sub_url).group(1)
                self._mixins_key = ''.join([str(MIXINS_KEY_TABLE[ord(c) % len(MIXINS_KEY_TABLE)]) for c in img_key + sub_key])[:32]
            except Exception as e:
                print(f"  ⚠️ 获取WBI key失败: {e}，使用默认获取方式")
                self._mixins_key = get_mixins_key()
        return self._mixins_key

    def set_cookie(self, cookie: str):
        """设置Cookie"""
        self.cookie = cookie
        self.session.headers["Cookie"] = cookie

    # ========== 扫码登录 ==========

    def login_by_qrcode(self) -> dict:
        """生成B站扫码登录二维码"""
        resp = self.session.get(
            "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
        ).json()
        if resp.get("code") != 0:
            raise Exception(f"生成二维码失败: {resp.get('message', '')}")
        return resp["data"]

    def check_qrcode_login(self, qrcode_key: str) -> dict:
        """轮询检查扫码登录状态"""
        resp = self.session.get(
            "https://passport.bilibili.com/x/passport-login/web/qrcode/poll",
            params={"qrcode_key": qrcode_key},
        )
        json_body = resp.json()
        code = json_body.get("data", {}).get("code", -1)
        url = json_body.get("data", {}).get("url", "")

        if code == 0:
            cookies = {}
            for cookie in resp.cookies:
                cookies[cookie.name] = cookie.value
            # 也尝试从Set-Cookie头解析
            set_cookie_raw = resp.headers.get("Set-Cookie", "")
            if set_cookie_raw:
                for part in set_cookie_raw.split(";"):
                    part = part.strip()
                    if "=" in part and part.split("=")[0].strip() in [
                        "SESSDATA", "bili_jct", "DedeUserID"
                    ]:
                        k, v = part.split("=", 1)
                        cookies[k] = v
            cookies_raw = "; ".join([f"{k}={v}" for k, v in cookies.items()])
            return {"status": "success", "url": url, "cookies_raw": cookies_raw}
        elif code == 86101:
            return {"status": "scanning", "url": ""}
        elif code == 86090:
            return {"status": "confirmed", "url": ""}
        elif code == 86038:
            return {"status": "expired", "url": ""}
        else:
            return {"status": "unknown", "url": url}

    # ========== 视频信息 ==========

    @staticmethod
    def extract_bvid(url: str) -> str:
        """从B站视频链接中提取BV号"""
        patterns = [
            r"(?:https?://)?(?:www\.)?bilibili\.com/video/(BV[a-zA-Z0-9]+)",
            r"(?:https?://)?b23\.tv/([a-zA-Z0-9]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        raise ValueError(f"无法从链接中提取BV号: {url}")

    def get_video_info(self, bvid: str) -> dict:
        """获取视频基本信息（标题、aid等）"""
        url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
        resp = self.session.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            raise Exception(f"获取视频信息失败: {data.get('message', '未知错误')}")
        return data["data"]

    # ========== 新版 Main API（cursor游标翻页） ==========

    def get_comments_page_main(self, aid: int, page: int = 0, page_size: int = 20, mode: int = 3, cursor_offset: str = "") -> dict:
        """
        使用 x/v2/reply/main 获取评论（游标翻页）

        Args:
            aid: 视频aid
            page: 仅用于日志显示
            page_size: 每页条数（<=20）
            mode: 3=热度排序, 2=时间排序
            cursor_offset: 游标偏移值（第1页传""）

        Returns:
            {"replies": [...], "cursor": {...}}
        """
        url = "https://api.bilibili.com/x/v2/reply/main"
        params = {
            "type": 1,
            "oid": aid,
            "mode": mode,
            "ps": page_size,
            "plat": 1,
        }
        if cursor_offset:
            # 使用游标翻页（不用pn）
            params["pagination_str"] = json.dumps({"offset": cursor_offset})
        else:
            params["pn"] = 1

        resp = self.session.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            raise Exception(f"获取评论失败 (code={data.get('code')}): {data.get('message', '未知错误')}")
        return data["data"]

    def get_all_comments(self, bvid: str, max_pages: int = 10) -> dict:
        """
        获取视频的所有评论。
        
        策略：用 main API (x/v2/reply/main) + cursor 游标翻页
        - 有Cookie时：先爬热度(mode=3)再爬时间(mode=2)，混合160+条
        - 无Cookie时：只爬一种，80条左右
        - 两种排序评论不重复，所以能翻倍

        Args:
            bvid: BV号
            max_pages: 最多爬取页码数（每页20条）

        Returns:
            {"title": ..., "bvid": ..., "aid": ..., "comments": [...]}
        """
        video_info = self.get_video_info(bvid)
        aid = video_info["aid"]
        title = video_info["title"]
        print(f"🎬 视频标题: {title}")
        print(f"📺 BV号: {bvid} | AID: {aid}")
        print(f"📊 页面显示评论数: {video_info['stat']['reply']}")

        all_comments = []
        seen_rpids = set()
        
        # 用两种排序方式各爬一轮，获得不同评论
        modes_to_try = [3, 2] if self.cookie else [2]
        
        for mode in modes_to_try:
            mode_name = "热度" if mode == 3 else "时间"
            print(f"\n📊 开始爬取 {mode_name}排序 评论...")
            cursor_offset = ""
            page = 0
            
            while page < max_pages:
                page += 1
                print(f"📥 [mode={mode}] 正在获取第 {page} 页...")
                try:
                    result = self.get_comments_page_main(
                        aid, page=page, page_size=20, mode=mode,
                        cursor_offset=cursor_offset
                    )
                    replies = result.get("replies", [])
                    cursor = result.get("cursor", {})
                    is_end = cursor.get("is_end", True)

                    if not replies or is_end:
                        print(f"   ✅ 没有更多评论了")
                        break

                    new_count = 0
                    for reply in replies:
                        rpid = reply.get("rpid", 0)
                        if rpid in seen_rpids:
                            continue
                        seen_rpids.add(rpid)
                        member = reply.get("member", {})
                        content = reply.get("content", {})
                        comment = {
                            "user": member.get("uname", "匿名"),
                            "content": content.get("message", ""),
                            "like_count": reply.get("like", 0),
                            "reply_count": reply.get("rcount", 0),
                            "time": reply.get("ctime", 0),
                            "rpid": rpid,
                        }
                        all_comments.append(comment)
                        new_count += 1

                    print(f"   ✅ 新增 {new_count} 条去重评论 (累计{len(all_comments)})")

                    if new_count == 0:
                        break

                    pagination_reply = cursor.get("pagination_reply", {})
                    next_offset = pagination_reply.get("next_offset", "")
                    if next_offset:
                        cursor_offset = next_offset
                    else:
                        print("   ✅ 无下一个游标，停止翻页")
                        break

                    time.sleep(0.5)
                except Exception as e:
                    print(f"   ❌ 第 {page} 页获取失败: {e}")
                    break

        print(f"\n📊 共获取到 {len(all_comments)} 条去重评论")
        return {"title": title, "bvid": bvid, "aid": aid, "comments": all_comments}

    # ========== WBI签名API（登录后才有效，可翻页获取大量评论） ==========

    def get_comments_page_wbi(self, aid: int, page: int = 1, page_size: int = 20, mode: int = 2) -> dict:
        """
        使用 x/v2/reply/wbi/main 获取某一页评论（需Cookie，可正常翻页）

        Args:
            aid: 视频aid
            page: 页码（1开始）
            page_size: 每页条数（<=20）
            mode: 3=热度排序, 2=时间排序

        Returns:
            {"replies": [...], "total": int, "page": int}
        """
        url = "https://api.bilibili.com/x/v2/reply/wbi/main"
        params = {
            "type": 1,
            "oid": aid,
            "mode": mode,
            "ps": page_size,
            "pn": page,
        }
        # 添加WBI签名
        signed_params = sign_wbi(params, self.mixins_key)
        resp = self.session.get(url, params=signed_params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            raise Exception(f"WBI获取评论失败 (code={data.get('code')}): {data.get('message', '未知错误')}")
        return data["data"]

    def get_all_comments_with_cookie(self, bvid: str, max_pages: int = 10) -> dict:
        """
        使用Cookie+WBI签名获取视频评论（可翻页获取大量评论）

        Args:
            bvid: BV号
            max_pages: 最多爬取页码数（每页20条）

        Returns:
            {"title": ..., "bvid": ..., "aid": ..., "comments": [...]}
        """
        video_info = self.get_video_info(bvid)
        aid = video_info["aid"]
        title = video_info["title"]
        total_replies = video_info['stat']['reply']
        print(f"🎬 视频标题: {title}")
        print(f"📺 BV号: {bvid} | AID: {aid}")
        print(f"📊 页面显示评论数: {total_replies}")

        all_comments = []
        seen_rpids = set()

        # 第1页用热度排序（mode=3），之后用时间排序（mode=2）获得更多不同评论
        for page in range(1, max_pages + 1):
            print(f"📥 正在获取第 {page} 页评论（WBI签名）...")
            try:
                mode = 3 if page == 1 else 2
                result = self.get_comments_page_wbi(aid, page=page, page_size=20, mode=mode)
                replies = result.get("replies", [])
                if not replies:
                    print("   ✅ 没有更多评论了")
                    break

                new_count = 0
                for reply in replies:
                    rpid = reply.get("rpid", 0)
                    if rpid in seen_rpids:
                        continue
                    seen_rpids.add(rpid)

                    member = reply.get("member", {})
                    content = reply.get("content", {})
                    comment = {
                        "user": member.get("uname", "匿名"),
                        "content": content.get("message", ""),
                        "like_count": reply.get("like", 0),
                        "reply_count": reply.get("rcount", 0),
                        "time": reply.get("ctime", 0),
                        "rpid": rpid,
                    }
                    all_comments.append(comment)
                    new_count += 1

                print(f"   ✅ 新增 {new_count} 条去重评论 (累计{len(all_comments)})")

                if new_count == 0:
                    print("   ✅ 没有新的评论了")
                    break

                time.sleep(0.3)

            except Exception as e:
                print(f"   ❌ 第 {page} 页获取失败: {e}")
                break

        print(f"\n📊 共获取到 {len(all_comments)} 条去重评论")
        return {"title": title, "bvid": bvid, "aid": aid, "comments": all_comments}

    # ========== 旧版API（保留备选） ==========

    def get_comments_page_old(self, aid: int, page: int = 1, page_size: int = 20) -> dict:
        """旧版API获取某一页评论（限3条）"""
        url = "https://api.bilibili.com/x/v2/reply"
        params = {
            "type": 1,
            "oid": aid,
            "pn": page,
            "ps": page_size,
            "sort": 2,
        }
        resp = self.session.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            raise Exception(f"获取评论失败 (code={data.get('code')}): {data.get('message', '未知错误')}")
        return data["data"]

    # ========== 统一入口 ==========

    def fetch_by_url(self, url: str, max_pages: int = 10, use_cookie: bool = False) -> dict:
        """
        通过视频链接直接获取评论（统一使用 x/v2/reply/main）

        Args:
            url: B站视频链接
            max_pages: 爬取页码数
            use_cookie: 是否使用Cookie（登录后默认也使用main API）

        Returns:
            {"title": ..., "bvid": ..., "aid": ..., "comments": [...]}
        """
        bvid = self.extract_bvid(url)
        return self.get_all_comments(bvid, max_pages=max_pages)


def main():
    """命令行测试入口"""
    fetcher = BilibiliCommentFetcher()

    print("=" * 50)
    print("  🎬 B站评论爬取器")
    print("=" * 50)
    print("\n使用 x/v2/reply/main API（无需Cookie，可爬大量评论）")

    url = input("请输入B站视频链接: ").strip()
    if url:
        result = fetcher.fetch_by_url(url, max_pages=10)
        print(f"\n📊 共获取到 {len(result['comments'])} 条评论")
        for i, c in enumerate(result["comments"][:5], 1):
            print(f"  {i}. [{c['user']}] {c['content'][:80]}")


if __name__ == "__main__":
    main()
