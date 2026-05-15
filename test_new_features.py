"""
测试新功能：
1. WBI签名+扫码登录
2. snownlp情感分析
3. 旧API兼容
"""
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer
import time

print("=" * 50)
print("🧪 测试新功能")
print("=" * 50)

# 1. 测试旧API（不需要Cookie）
print("\n1️⃣ 测试旧API评论爬取...")
try:
    fetcher = BilibiliCommentFetcher()
    result = fetcher.fetch_by_url(
        "https://www.bilibili.com/video/BV1Mx5T6zERK/",
        max_pages=3
    )
    print(f"   ✅ 获取到 {len(result['comments'])} 条评论")
    for i, c in enumerate(result["comments"][:3]):
        print(f"   {i+1}. [{c['user']}] {c['content'][:50]}...")
except Exception as e:
    print(f"   ❌ 旧API失败: {e}")

# 2. 测试snownlp情感分析
print("\n2️⃣ 测试snownlp情感分析...")
try:
    if result and result.get("comments"):
        texts = [c["content"] for c in result["comments"] if c.get("content")]
        analyzer = DeepSeekAnalyzer()
        sentiment = analyzer.analyze_sentiment_real(texts)
        print(f"   ✅ 情感分析: 正面{round(sentiment['正面'])}% | "
              f"中性{round(sentiment['中性'])}% | 负面{round(sentiment['负面'])}%")
except Exception as e:
    print(f"   ❌ 情感分析失败: {e}")

# 3. 测试WBI签名函数
print("\n3️⃣ 测试WBI签名函数...")
try:
    from bilibili_comment_fetcher import get_mixins_key, sign_wbi
    key = get_mixins_key()
    params = sign_wbi({"type": 1, "oid": 12345, "mode": 3, "ps": 20}, key)
    print(f"   ✅ WBI签名成功")
    print(f"   wts: {params.get('wts')}")
    print(f"   w_rid: {params.get('w_rid')[:8]}...")
except Exception as e:
    print(f"   ❌ WBI签名失败: {e}")

# 4. 测试扫码登录API
print("\n4️⃣ 测试B站扫码登录API...")
try:
    qr_data = fetcher.login_by_qrcode()
    print(f"   ✅ 二维码生成成功")
    print(f"   Key: {qr_data['qrcode_key']}")
    print(f"   URL: {qr_data['url'][:60]}...")
except Exception as e:
    print(f"   ❌ 扫码登录API失败: {e}")

# 5. 测试jieba关键词
print("\n5️⃣ 测试jieba关键词统计...")
try:
    if result and result.get("comments"):
        texts = [c["content"] for c in result["comments"] if c.get("content")]
        keywords = analyzer.extract_keywords(texts, top_n=5)
        print(f"   ✅ Top 5 关键词:")
        for kw in keywords:
            print(f"      {kw['词']}: {kw['次数']}次")
except Exception as e:
    print(f"   ❌ 关键词统计失败: {e}")

print("\n" + "=" * 50)
print("所有测试完成！")
print("=" * 50)
