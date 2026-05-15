"""
全面数据真实性检查 + API限制验证
"""
import requests, re, time, json
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer

print("=" * 70)
print("🔍 全面数据真实性检查 + B站API限制验证")
print("=" * 70)

# ==================== 第一部分：API限制 ====================
print("\n📌 第一部分：B站API限制检查")
print("-" * 50)

# 找一个热门视频测试
test_url = input("请输入一个B站热门视频链接（评论多的）：").strip()
if not test_url:
    test_url = "https://www.bilibili.com/video/BV1GJ411x7hQ"
    print(f"   (使用默认链接: {test_url})")

# 1. 查看视频页面实际评论数
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com"})

fetcher = BilibiliCommentFetcher()
bvid = fetcher.extract_bvid(test_url)
video_info = fetcher.get_video_info(bvid)
aid = video_info["aid"]
print(f"\n🎬 视频: {video_info['title']}")
print(f"📊 B站页面显示评论数: {video_info['stat']['reply']} 条")

# 2. 测试API每页返回
print(f"\n📥 测试旧版API (x/v2/reply) 分页:")
total_from_api = 0
for pn in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]:
    try:
        r = s.get("https://api.bilibili.com/x/v2/reply", 
                   params={"type": 1, "oid": aid, "pn": pn, "ps": 20, "sort": 2},
                   timeout=10).json()
        repl = r["data"].get("replies", [])
        if not repl:
            print(f"  第{pn}页: 0条 ❌ 没有更多了")
            break
        print(f"  第{pn}页: {len(repl)} 条 (API总评论: {r['data']['page']['acount']})")
        total_from_api += len(repl)
        time.sleep(0.3)
    except Exception as e:
        print(f"  第{pn}页: 错误 - {e}")
        break

print(f"\n📊 旧API总共只能获取: {total_from_api} 条")
print(f"📊 页面显示: {video_info['stat']['reply']} 条")
print(f"🔴 对比: 只能获取 {(total_from_api/video_info['stat']['reply']*100) if video_info['stat']['reply'] > 0 else 0:.1f}% 的评论")

# ==================== 第二部分：Pages参数验证 ====================
print(f"\n📌 第二部分：Pages参数效果验证")
print("-" * 50)

fetcher = BilibiliCommentFetcher()
r1 = fetcher.fetch_by_url(test_url, max_pages=3)
print(f"   pages=3 → 获取到: {len(r1['comments'])} 条")

r2 = fetcher.fetch_by_url(test_url, max_pages=10)
print(f"   pages=10 → 获取到: {len(r2['comments'])} 条")

r3 = fetcher.fetch_by_url(test_url, max_pages=20)
print(f"   pages=20 → 获取到: {len(r3['comments'])} 条")

if len(r1['comments']) == len(r2['comments']) == len(r3['comments']):
    print(f"\n⚠️ 结论: Pages参数确实看起来没效果！")
    print(f"   原因: B站旧版API只能获取热评,后面的页码为空")
    print(f"   解决方案: 需要用WBI签名新版API(需要Cookie)")
else:
    print(f"\n✅ 结论: Pages参数有效！说明这个视频评论够多")

# ==================== 第三部分：AI数据真实性 ====================
print(f"\n📌 第三部分：AI数据真实性检查")
print("-" * 50)

analyzer = DeepSeekAnalyzer()

print("\n✅ 100%真实的数据:")
print("   - 视频标题 → 来自B站API,无加工")
print("   - 评论内容 → 来自B站API,无加工")
print("   - 评论条数 → 实际爬取数量")
print(f"   - 关键词次数 → jieba统计真实词频")

# 展示jieba分词的真实性
texts = [c["content"] for c in r1["comments"] if c.get("content")]
kw = analyzer.extract_keywords(texts, top_n=15)
print(f"\n   关键词统计示例 (jieba分词,非AI):")
for k in kw[:8]:
    print(f"     '{k['词']}' 出现 {k['次数']} 次")

print(f"\n⚠️ AI生成(可能凭空编造)的数据:")
print("   - 情感百分比 → AI估算,评论太少时完全不准确")
print("     (比如只有3条评论,AI说0%正面100%负面,这是AI自己算的)")
print("   - 热门话题 → AI总结,基于真实评论但可能过度延伸")
print("   - 用户关注点 → AI总结,基于真实评论但可能脑补")
print("   - 改进建议 → AI总结,基于真实评论但可能添油加醋")
print("   - 分析报告 → AI写的文章,会基于真实数据但也会自我发挥")

print(f"\n📋 建议:")
print("   1. 评论数<10时,AI的情感分析和报告可信度低")
print(f"   2. 关键词和评论内容是唯一100%准确的数据")
print("   3. 评论越多,AI分析越准(建议爬取评论>50条)")

# ==================== 第四部分：其他问题 ====================
print(f"\n📌 第四部分：页面卡住问题检查")
print("-" * 50)
print("   1. AI调用DeepSeek较慢(通常5-30秒),页面卡住是正常的")
print("   2. 目前的进度动画虽然加了,但AI调用期间前端可能无响应")
print("   3. 可以用server-sent events(SSE)方式解决,但改动较大")
