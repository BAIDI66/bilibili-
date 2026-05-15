"""调试关键词统计"""
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer

print("🚀 测试关键词统计...\n")

# 爬取评论
fetcher = BilibiliCommentFetcher()
result = fetcher.fetch_by_url(
    "https://www.bilibili.com/video/BV1Y198BkEJL/",
    max_pages=5
)

texts = [c["content"] for c in result["comments"] if c.get("content")]
print(f"📊 共 {len(texts)} 条评论\n")

# 关键词提取
analyzer = DeepSeekAnalyzer()
keywords = analyzer.extract_keywords(texts, top_n=15)

print("🔑 关键词统计结果：")
print("=" * 40)
for kw in keywords:
    print(f"  {kw['词']:10s} → {kw['次数']:3d}次")

print("\n✅ 测试完成")
