"""
调试工具：检查数据流中哪些是真实数据、哪些是AI瞎编的
"""

import json
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer

print("=" * 60)
print("🔍 数据真实性检查")
print("=" * 60)

# 1. 爬取真实评论
print("\n📥 第1步：从B站API爬取评论（100%真实数据）")
fetcher = BilibiliCommentFetcher()
r = fetcher.fetch_by_url("https://www.bilibili.com/video/BV1cZRXBdEao/", max_pages=2)
print(f"   标题: {r['title']}")
print(f"   真实评论数: {len(r['comments'])} 条")
print(f"   前10条真实评论:")
for i, c in enumerate(r['comments'][:10], 1):
    print(f"     {i}. [{c['user']}] {c['content'][:80]}")

# 2. jieba关键词统计（真实统计，不是AI编的）
print("\n📊 第2步：jieba分词统计关键词（100%真实）")
texts = [c["content"] for c in r["comments"] if c.get("content")]
analyzer = DeepSeekAnalyzer()
keywords = analyzer.extract_keywords(texts, top_n=15)
print(f"   关键词结果:")
for kw in keywords:
    print(f"     {kw['词']}: {kw['次数']}次")

# 3. AI情感分析（可能不准确！）
print("\n🤖 第3步：AI情感分析（AI估算，可能不准）")
ai_result = analyzer.analyze_sentiment_and_topics(texts, r["title"])
print(f"   情感分析: {ai_result.get('情感分析', {})}")
print(f"   热门话题: {ai_result.get('热门话题', [])}")
print(f"   用户关注点: {ai_result.get('用户关注点', [])}")
print(f"   改进建议: {ai_result.get('改进建议', [])}")

# 4. AI报告
print("\n📝 第4步：AI生成报告")
report = analyzer.generate_report(texts, r["title"], keywords, ["content", "emotion"])
print(f"   报告长度: {len(report)} 字")
print(f"   报告预览:")
print(f"   {report[:200]}...")

print("\n" + "=" * 60)
print("📋 数据真实性总结")
print("=" * 60)
print("  ✅ 视频标题: 真实（来自B站API）")
print("  ✅ 评论内容: 真实（来自B站API）")
print("  ✅ 评论条数: 真实（实际爬取数量）")
print("  ✅ 关键词次数: 真实（jieba分词统计）")
print("  ⚠️  情感百分比: AI估算，仅供参考")
print("  ⚠️  热门话题: AI总结，基于真实评论但可能有偏差")
print("  ⚠️  用户关注点: AI总结，基于真实评论但可能有偏差")
print("  ⚠️  改进建议: AI总结，基于真实评论但可能有偏差")
print("  ⚠️  分析报告: AI撰写，基于真实数据但可能有添油加醋")
print("=" * 60)
