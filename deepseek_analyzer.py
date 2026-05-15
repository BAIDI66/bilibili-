"""
DeepSeek API 分析模块
- 关键词: 使用 jieba 统计词频（备用展示）
- 观点统计: 使用 DeepSeek AI 分类统计高频想法/观点
  - 如：夸视频好看的23条，讨论UP主优秀的15条...
- 情感分析: 使用 snownlp 做真实情感评分统计
- 话题/建议: 调用 DeepSeek API
- 报告生成: 根据用户选择的侧重方向生成分析文章
"""

import os
import re
import json
import math
import jieba
import statistics
from collections import Counter
from openai import OpenAI
from dotenv import load_dotenv
from snownlp import SnowNLP


# 停用词表 - 过滤无意义的词
STOP_WORDS = set("""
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

# 报告侧重方向选项
REPORT_FOCUS_OPTIONS = {
    "content": "视频内容质量分析",
    "up_performance": "UP主表现评价",
    "emotion": "观众情感与共鸣",
    "improvement": "改进建议汇总",
    "insight": "行业/现象洞察",
}

# 侧重方向对应的写作提示
FOCUS_PROMPTS = {
    "content": """
- 重点分析观众对视频内容的整体评价（如质量、创意、节奏、干货程度等）
- 总结哪类内容最受欢迎，哪类内容有争议
- 结合关键词数据支撑观点
""",
    "up_performance": """
- 重点分析观众对UP主的表现评价（如解说风格、专业度、幽默感等）
- 总结UP主的优点和待改进之处
- 引用具体评论案例佐证
""",
    "emotion": """
- 重点分析观众在评论中表露的情感（如共鸣、感动、欢乐、愤怒等）
- 挖掘情感背后的原因和故事
- 总结视频引发的情感共鸣点
""",
    "improvement": """
- 重点汇总观众提出的改进建议（如画质、音效、时长、内容方向等）
- 分析各建议的普遍性和重要性
- 给出优先级排序和具体改进方向
""",
    "insight": """
- 从评论区中洞察更广泛的行业现象或社会趋势
- 分析该视频反映的圈层文化、观众偏好变化等
- 提出有深度的见解和观察
""",
}

# 默认的观点分类标签
DEFAULT_OPINION_CATEGORIES = [
    "夸视频内容好/有趣/好看",
    "夸UP主表现好/有魅力",
    "表达感动/共鸣/被打动",
    "提建议/批评/改进意见",
    "讨论视频中提到的具体内容/话题",
    "表达期待/催更",
    "分享个人经历/感受",
    "玩梗/搞笑/互动",
]


class DeepSeekAnalyzer:
    """DeepSeek 分析器"""

    def __init__(self, api_key: str = None):
        """优先级: 参数 > 环境变量 > .env 文件"""
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY") or self._get_builtin_key()
        if not self.api_key:
            raise ValueError(
                "❌ 未设置 DeepSeek API 密钥！\n"
                "请在页面顶部填写你的 DeepSeek API Key，或在 .env 文件中设置 DEEPSEEK_API_KEY。"
            )

        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://api.deepseek.com",
        )
        jieba.initialize()

    @staticmethod
    def _get_builtin_key() -> str:
        """从同级 .env 文件读取 API 密钥"""
        try:
            env_path = os.path.join(os.path.dirname(__file__), ".env")
            if os.path.exists(env_path):
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.startswith("DEEPSEEK_API_KEY="):
                            return line.strip().split("=", 1)[1]
        except:
            pass
        return ""

    # ========== 关键词统计（jieba） ==========

    def extract_keywords(self, texts: list, top_n: int = 15) -> list:
        """jieba 词频统计（备用功能）"""
        if not texts:
            return []

        all_words = []
        for text in texts:
            words = jieba.lcut(text)
            for word in words:
                word = word.strip()
                if (len(word) >= 2 and len(word) <= 4
                        and word not in STOP_WORDS
                        and not re.match(r'^\d+$', word)
                        and not re.match(r'^[\W_]+$', word)):
                    if len(word) >= 3:
                        skip_chars = set('的太很也会就能')
                        if any(c in skip_chars for c in word[1:-1]):
                            continue
                    all_words.append(word)

        word_counts = Counter(all_words)
        result = []
        for word, count in word_counts.most_common(top_n):
            result.append({"词": word, "次数": count})
        return result

    # ========== 观点分类统计（AI 驱动） ==========

    def classify_opinions(self, texts: list) -> list:
        """
        使用 DeepSeek AI 对评论进行观点分类统计

        Args:
            texts: 评论文本列表

        Returns:
            [{"观点": "夸视频内容好", "数量": 23, "例子": "..."}, ...]
        """
        if not texts:
            return []

        print("🤖 正在对评论进行观点分类（AI分析）...")

        # 将所有评论分批送入AI（一次最多分析80条，如果太多就采样）
        sample_texts = texts
        if len(texts) > 80:
            # 采样：取前40条 + 随机40条
            step = max(1, len(texts) // 80)
            sample_texts = texts[::step][:80]

        # 构建分类提示
        batch_text = "\n---\n".join(
            [f"评论{i+1}: {text}" for i, text in enumerate(sample_texts)]
        )

        prompt = f"""你是一个专业的评论分析员。请将以下{len(sample_texts)}条B站视频评论按"观点/想法"分类统计。

要求：
1. 先阅读所有评论，找出5-8个最常见的观点类别
2. 每个类别必须有一个清晰的中文名称（如"夸视频好看"、"催更"、"讨论内容"等）
3. 统计每条评论属于哪个类别
4. 类别要覆盖大部分评论，剩余的归为"其他"

评论列表：
{batch_text}

请严格按照以下 JSON 格式输出（不要其他内容）：
{{
    "观点统计": [
        {{"观点": "类别名称", "数量": 数字, "典型评论": "一条典型的评论原文片段"}},
        ...
    ]
}}

注意：
- 观点名称控制在10个字以内
- 数量必须是准确的统计数字
- 典型评论引用原文不要超过40个字
- 按数量从大到小排序
- 不要编造，只基于评论原文分析
"""
        try:
            result = self._call_deepseek(prompt)
            opinions = result.get("观点统计", [])

            # 验证数量总和不超过评论总数
            total = sum(o.get("数量", 0) for o in opinions)
            if total > len(sample_texts):
                # AI可能算多了，按比例修正
                ratio = len(sample_texts) / total
                for o in opinions:
                    o["数量"] = max(1, round(o["数量"] * ratio))

            # 添加百分比
            for o in opinions:
                o["占比"] = round(o["数量"] / len(sample_texts) * 100, 1)

            print(f"   ✅ 识别出 {len(opinions)} 个观点类别")
            for o in opinions:
                print(f"     {o['观点']}: {o['数量']}条 ({o['占比']}%)")

            return opinions

        except Exception as e:
            print(f"   ❌ AI观点分类失败: {e}")
            return []

    # ========== 情感分析（snownlp 真实统计） ==========

    def analyze_sentiment_real(self, texts: list) -> dict:
        """
        使用 snownlp 对每条评论做真实情感评分，然后统计正/负/中性比例

        Returns:
            {"正面": 百分比, "负面": 百分比, "中性": 百分比}
        """
        if not texts:
            return {"正面": 0, "负面": 0, "中性": 0}

        scores = []
        for text in texts:
            try:
                s = SnowNLP(text)
                scores.append(s.sentiments)
            except:
                scores.append(0.5)  # 无法分析时默认为中性

        positive = sum(1 for s in scores if s > 0.6)
        negative = sum(1 for s in scores if s < 0.4)
        neutral = sum(1 for s in scores if 0.4 <= s <= 0.6)

        total = len(scores)
        return {
            "正面": round(positive / total * 100, 1),
            "负面": round(negative / total * 100, 1),
            "中性": round(neutral / total * 100, 1),
        }

    # ========== AI 调用 ==========

    def _call_deepseek(self, prompt: str, max_tokens: int = 2000) -> dict:
        """调用 DeepSeek API 返回 JSON"""
        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个专业的数据分析师。请严格按照 JSON 格式输出分析结果，不要输出其他内容。",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=max_tokens,
            )
            result_text = response.choices[0].message.content.strip()
            json_match = re.search(r"\{.*\}", result_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                print("  ⚠️ AI 返回格式异常，尝试直接解析...")
                try:
                    return json.loads(result_text)
                except:
                    return {}
        except Exception as e:
            print(f"  ❌ AI 调用失败: {e}")
            return {}

    def _call_deepseek_text(self, prompt: str, max_tokens: int = 2000) -> str:
        """调用 DeepSeek API 返回纯文本"""
        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个专业的内容分析师，擅长基于数据撰写深入浅出的分析报告。语言简洁有力，有数据支撑。",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.5,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"  ❌ AI 调用失败: {e}")
            return ""

    # ========== AI 分析（话题、建议） ==========

    def analyze_topics_and_suggestions(self, texts: list, title: str) -> dict:
        """分析热门话题、用户关注点、改进建议"""
        if not texts:
            return {"热门话题": [], "用户关注点": [], "改进建议": []}

        sample_texts = texts
        if len(texts) > 100:
            sorted_texts = sorted(texts, key=len)
            mid = len(sorted_texts) // 2
            sample_texts = sorted_texts[mid - 50:mid + 50]

        batch_text = "\n---\n".join(
            [f"{idx + 1}. {text}" for idx, text in enumerate(sample_texts)]
        )

        prompt = f"""你是一位专业的数据分析师。请分析以下B站视频的评论区内容，找出其中的热门话题、用户关注点和改进建议。

视频标题：{title}

评论内容（共 {len(sample_texts)} 条）：
{batch_text}

请严格按照以下 JSON 格式输出：
{{
    "热门话题": ["话题1", "话题2", "话题3", ...],
    "用户关注点": ["关注点1", "关注点2", ...],
    "改进建议": ["建议1", "建议2", ...]
}}

注意：每个列表至少要有1项，最多5项。只输出JSON，不要其他内容。
"""
        return self._call_deepseek(prompt)

    # ========== 报告生成 ==========

    def generate_report(self, texts: list, title: str, keywords: list,
                        focuses: list, custom_focus: str = "",
                        sentiment: dict = None, opinions: list = None) -> str:
        """
        根据用户选择的侧重方向，生成300-800字分析报告

        Args:
            texts: 评论文本列表
            title: 视频标题
            keywords: 关键词列表
            focuses: 侧重方向列表
            custom_focus: 自定义侧重方向
            sentiment: 情感分析结果
            opinions: 观点分类统计结果

        Returns:
            报告文章（纯文本）
        """
        if not texts:
            return "没有评论数据，无法生成报告。"

        sample_texts = texts
        if len(texts) > 80:
            sorted_texts = sorted(texts, key=len)
            mid = len(sorted_texts) // 2
            sample_texts = sorted_texts[mid - 40:mid + 40]

        # 构建侧重方向描述
        focus_descriptions = []
        for f in focuses:
            if f in REPORT_FOCUS_OPTIONS:
                focus_descriptions.append(f"【{REPORT_FOCUS_OPTIONS[f]}】\n{FOCUS_PROMPTS[f]}")

        if custom_focus and custom_focus.strip():
            focus_descriptions.append(f"【自定义分析方向】\n- {custom_focus.strip()}")

        if not focus_descriptions:
            focus_descriptions = list(FOCUS_PROMPTS.values())

        focus_text = "\n".join(focus_descriptions)

        # 观点统计数据
        opinion_text = ""
        if opinions:
            opinion_text = "\n观点分布:\n"
            for o in opinions:
                opinion_text += f"- {o['观点']}: {o['数量']}条 ({o['占比']}%)\n"

        # 情感数据
        sentiment_text = f"正面{round(sentiment['正面'])}%/中性{round(sentiment['中性'])}%/负面{round(sentiment['负面'])}%" if sentiment else ""

        # 评论样本
        batch_text = "\n---\n".join(
            [f"{idx + 1}. {text}" for idx, text in enumerate(sample_texts[:60])]
        )

        prompt = f"""你是一位资深内容分析师，请为以下B站视频的评论区撰写一篇分析报告。

== 视频信息 ==
标题：{title}

== 评论区观点分布（AI统计） ==
{opinion_text}

== 真实情感数据 ==
{sentiment_text}

== 评论内容（共 {len(sample_texts)} 条）==
{batch_text}

== 写作要求 ==
1. 字数300-800字，语言简洁有力，有真实数据支撑
2. ⚠️ 绝对禁止使用任何Markdown格式！不要用# ** ## * - 等符号
3. 用emoji表情作为分段标题，文字之间自然换行
4. ⚠️ 严禁编造数字！只能用我给你的观点分布数据和情感百分比
5. 引用评论时写"有观众说…"或"一条评论提到…"

== 输出格式 ==
🔍 整体印象
[写两段文字分析]

[emoji对应的分段标题]
[写几段文字分析]

== 报告侧重方向 ==
{focus_text}

直接输出报告正文，不要JSON，不要Markdown符号。
"""

        print("🤖 正在生成分析报告...")
        report = self._call_deepseek_text(prompt, max_tokens=2500)

        if not report:
            return "报告生成失败，请重试。"

        return report

    # ========== 主分析流程 ==========

    def analyze_comments(self, comments_data: dict, focuses: list = None,
                         custom_focus: str = "", sentiment: dict = None) -> dict:
        """
        分析评论区内容

        Args:
            comments_data: fetch_by_url() 返回的数据
            focuses: 报告侧重方向列表
            custom_focus: 自定义侧重方向
            sentiment: 情感分析结果（如已外部计算）

        Returns:
            分析结果字典
        """
        title = comments_data.get("title", "未知视频")
        comments = comments_data.get("comments", [])

        if not comments:
            return {"error": "没有评论数据可分析"}

        comment_texts = [c["content"] for c in comments if c.get("content")]
        total_comments = len(comment_texts)

        print(f"\n🔍 开始分析 {total_comments} 条评论...")

        # 1. jieba 词频
        print("📊 正在统计关键词（jieba 词频）...")
        keywords = self.extract_keywords(comment_texts, top_n=15)

        # 2. AI观点分类统计（新！替代原来的纯词频关键词展示）
        print("🧠 正在分析评论观点分布（AI分类）...")
        opinions = self.classify_opinions(comment_texts)

        # 3. snownlp 真实情感统计
        print("📈 正在计算情感倾向（snownlp 真实统计）...")
        if sentiment:
            real_sentiment = sentiment
        else:
            real_sentiment = self.analyze_sentiment_real(comment_texts)
        print(f"   ✅ 正面 {real_sentiment['正面']}% | 中性 {real_sentiment['中性']}% | 负面 {real_sentiment['负面']}%")

        # 4. AI 分析话题和建议
        print("🤖 正在调用 DeepSeek 分析话题和建议...")
        ai_result = self.analyze_topics_and_suggestions(comment_texts, title)

        # 5. 生成报告文章
        if focuses:
            print("📝 正在生成分析报告...")
            report = self.generate_report(
                comment_texts, title, keywords, focuses, custom_focus,
                real_sentiment, opinions
            )
        else:
            report = ""

        # 6. 合并结果
        final_result = {
            "关键词": keywords,
            "观点统计": opinions,  # 新增！
            "情感分析": real_sentiment,
            "热门话题": ai_result.get("热门话题", []),
            "用户关注点": ai_result.get("用户关注点", []),
            "改进建议": ai_result.get("改进建议", []),
            "分析评论总数": total_comments,
            "报告": report,
        }

        print("✅ 分析完成！")
        return final_result
