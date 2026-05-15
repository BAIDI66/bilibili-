"""调试：直接检查原始评论数据和词频统计"""
from bilibili_comment_fetcher import BilibiliCommentFetcher
from collections import Counter
import jieba

print("=" * 60)
print("🔍 第一步：检查原始评论数据")
print("=" * 60)

# 爬取评论
fetcher = BilibiliCommentFetcher()
result = fetcher.fetch_by_url(
    "https://www.bilibili.com/video/BV1Y198BkEJL/",
    max_pages=5
)

comments = [c["content"] for c in result["comments"] if c.get("content")]
print(f"\n📊 共 {len(comments)} 条评论")

# 打印前10条评论原文
print("\n前10条评论原文：")
for i, c in enumerate(comments[:10]):
    print(f"  {i+1:2d}. [{len(c):3d}字] {c}")

# 检查是否有重复评论
unique = set(comments)
print(f"\n📊 去重后评论数: {len(unique)} (重复: {len(comments)-len(unique)}条)")

print("\n" + "=" * 60)
print("🔍 第二步：jieba分词后直接统计词频（最简单的方式）")
print("=" * 60)

# 最朴素的统计：把所有词放一起数次数
all_words = []
stop_words = set("""
的 了 在 是 我 有 和 就 不 人 都 一 一个 上 也 很 到 说 要 去 你
会 着 没有 看 好 自己 这 他 她 它 们 那 什么 怎么 为什么 因为
所以 但是 如果 虽然 然后 这个 那个 这些 那些 可以 应该 能够
还有 不要 不是 就是 只是 还是 或者 而且 其实 真的 觉得 感觉
真的 非常 比较 有点 一些 很多 大家 我们 你们 他们 已经 已经
被 把 让 对 从 没 吧 吗 啊 呢 呀 哦 嗯 哈 呵 嘻 啦 哟 呗 嘛
up up主 视频 评论 哈哈哈哈 哈哈哈 哈哈 啊啊啊 啊啊 呜呜 呜呜呜
牛逼 nb 666 6666 太 了 看 过 来 这 那 很 超 级 无 敌 绝 了
直接 进行 没有 这个 那个 什么 怎么 不会 还是 就是 只是 但是
可以 应该 能够 可能 需要 通过 使用 一个 一种 方面 以及 之间
doge 笑哭 捂脸 流泪 点赞 哈哈哈 呵呵 呜呜 啊啊
""".split())

for text in comments:
    words = jieba.lcut(text)
    for word in words:
        word = word.strip()
        if (len(word) >= 2 and len(word) <= 4
                and word not in stop_words
                and not word.isdigit()
                and not all(c in '太的很是也就会能' for c in word)):
            all_words.append(word)

word_counts = Counter(all_words)
top_words = word_counts.most_common(15)

print(f"\n🗣️ 总词数: {len(all_words)}, 不同词数: {len(word_counts)}")
print("\n🔑 Top 15 关键词（最简单词频统计）:")
print("  词        | 出现次数")
print("  " + "-" * 30)
for word, count in top_words:
    bar = "█" * min(count, 30)
    print(f"  {word:6s}   | {count:3d}次 {bar}")

# 看看这些词都是5的倍数吗？
print("\n" + "=" * 60)
print("验证：数字是否全是5的倍数？")
print("=" * 60)
all_5x = all(c % 5 == 0 for w, c in top_words)
print(f"Top15词频是否全是5的倍数: {all_5x}")

# 看看中间分布：第11~30名的词
print("\n第11~30名的词频分布:")
mid_words = word_counts.most_common(30)
for word, count in mid_words[15:30]:
    print(f"  {word:6s}: {count}")
