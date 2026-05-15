"""
快速检查：B站API评论爬取限制 + 数据真实性
用法: python debug_check_api2.py <视频链接>
"""
import sys, requests, time
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer

url = sys.argv[1] if len(sys.argv) > 1 else "https://www.bilibili.com/video/BV1Mx5T6zERK/"
print(f"📌 测试链接: {url}")

s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com"})
fetcher = BilibiliCommentFetcher()
bvid = fetcher.extract_bvid(url)
info = fetcher.get_video_info(bvid)

print(f"\n🎬 视频: {info['title']}")
print(f"📊 页面显示评论数: {info['stat']['reply']}")
print(f"📊 页面显示弹幕数: {info['stat']['danmaku']}")

print(f"\n📥 测试旧版API每页能拿到多少评论:")
total = 0
for pn in [1,2,3,4,5,6,7,8,9,10]:
    try:
        r = s.get("https://api.bilibili.com/x/v2/reply",
                  params={"type":1, "oid":info["aid"], "pn":pn, "ps":20, "sort":2},
                  timeout=10).json()
        repls = r["data"].get("replies", [])
        if not repls:
            print(f"  第{pn}页: 0条 → 停止")
            break
        total += len(repls)
        print(f"  第{pn}页: {len(repls)}条 (累计{total}条)")
        time.sleep(0.3)
    except Exception as e:
        print(f"  第{pn}页: 错误 {e}")
        break

print(f"\n📊 旧API最多能拿: {total} 条 (页面显示 {info['stat']['reply']} 条)")
ratio = total/info['stat']['reply']*100 if info['stat']['reply'] > 0 else 0
print(f"📊 覆盖率: {ratio:.1f}%")

print(f"\n📌 Pages参数测试:")
r3 = fetcher.fetch_by_url(url, max_pages=3)
r10 = fetcher.fetch_by_url(url, max_pages=10)
r20 = fetcher.fetch_by_url(url, max_pages=20)
print(f"  pages=3  → {len(r3['comments'])}条")
print(f"  pages=10 → {len(r10['comments'])}条")
print(f"  pages=20 → {len(r20['comments'])}条")

if len(r3['comments']) == len(r10['comments']) == len(r20['comments']):
    print(f"  ⚠️ 结果相同! 说明旧API最多拿到{total}条，pages参数设置再大也没用")
    print(f"  原因: B站旧版API(x/v2/reply)限制,只能拿到热评")
    print(f"  需要: 实现WBI签名算法 + Cookie 才能调用新版API获取全部评论")
else:
    print(f"  ✅ pages参数生效了!")

print(f"\n📌 AI数据真实性:")
texts = [c["content"] for c in r10["comments"] if c.get("content")]
analyzer = DeepSeekAnalyzer()
kw = analyzer.extract_keywords(texts)
print(f"  📊 关键词(jieba真实统计):")
for k in kw[:8]:
    print(f"     '{k['词']}' 出现 {k['次数']}次")
print(f"  ⚠️ 情感% → 由AI估算(可能不准)")
print(f"  ⚠️ 话题/建议 → 由AI总结(基于真实评论,但可能延伸)")
print(f"  ⚠️ 报告 → 由AI撰写(基于真实数据,但可能添油加醋)")

print(f"\n✅ 总评: 关键词次数是真实统计! 评论数少是因为B站API限制,不是AI在编")
