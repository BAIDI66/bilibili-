"""
B站评论区分析工具
入口程序 - 整合评论爬取 + DeepSeek AI 分析
支持交互式输入和命令行参数两种方式
"""

import json
import sys
import argparse
from bilibili_comment_fetcher import BilibiliCommentFetcher
from deepseek_analyzer import DeepSeekAnalyzer


def print_banner():
    """打印欢迎横幅"""
    banner = """
╔══════════════════════════════════════════╗
║      🎬 B站评论区 AI 分析工具            ║
║      爬取评论 + DeepSeek 智能分析        ║
╚══════════════════════════════════════════╝
    """
    print(banner)


def print_result(result: dict):
    """格式化打印分析结果"""
    print("\n" + "=" * 60)
    print("📊  评论分析报告")
    print("=" * 60)

    # 1. 基本信息
    total = result.get("分析评论总数", 0)
    print(f"\n📈 共分析评论数: {total} 条")

    # 2. 情感分析
    sentiments = result.get("情感分析", {})
    if sentiments:
        print(f"\n💬 情感倾向分析:")
        print(f"   😊 正面: {sentiments.get('正面', 0)}%")
        print(f"   😡 负面: {sentiments.get('负面', 0)}%")
        print(f"   😐 中性: {sentiments.get('中性', 0)}%")

    # 3. 关键词
    keywords = result.get("关键词", [])
    if keywords:
        print(f"\n🔑 高频关键词 Top 15:")
        for i, kw in enumerate(keywords[:15], 1):
            print(f"   {i:2d}. {kw['词']:12s} (出现约 {kw['次数']} 次)")

    # 4. 热门话题
    topics = result.get("热门话题", [])
    if topics:
        print(f"\n🔥 热门话题:")
        for i, topic in enumerate(topics, 1):
            print(f"   {i}. {topic}")

    # 5. 用户关注点
    concerns = result.get("用户关注点", [])
    if concerns:
        print(f"\n🎯 用户关注点:")
        for i, concern in enumerate(concerns, 1):
            print(f"   {i}. {concern}")

    # 6. 改进建议
    suggestions = result.get("改进建议", [])
    if suggestions:
        print(f"\n💡 改进建议:")
        for i, suggestion in enumerate(suggestions, 1):
            print(f"   {i}. {suggestion}")

    print("\n" + "=" * 60)


def run(url: str, max_pages: int = 10, save: bool = True):
    """执行分析流程"""
    # 1. 爬取评论
    print(f"🕷️  开始爬取评论（最大 {max_pages} 页）...")
    fetcher = BilibiliCommentFetcher()
    comments_data = fetcher.fetch_by_url(url, max_pages=max_pages)

    if not comments_data.get("comments"):
        print("❌ 未获取到任何评论，无法分析")
        return

    # 2. AI 分析
    print(f"\n🤖 调用 DeepSeek API 进行分析中...")
    analyzer = DeepSeekAnalyzer()
    result = analyzer.analyze_comments(comments_data)

    if "error" in result:
        print(f"❌ 分析出错: {result['error']}")
        return

    # 3. 输出结果
    print_result(result)

    # 4. 保存结果
    if save:
        filename = f"analysis_result_{comments_data['bvid']}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "视频信息": {
                        "标题": comments_data["title"],
                        "BV号": comments_data["bvid"],
                    },
                    "分析结果": result,
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
        print(f"✅ 结果已保存到: {filename}")

    print("\n✨ 分析完成！感谢使用 🎉")


def main():
    """主程序入口"""
    parser = argparse.ArgumentParser(description="B站评论区 AI 分析工具")
    parser.add_argument("url", nargs="?", help="B站视频链接")
    parser.add_argument(
        "-p", "--pages",
        type=int,
        default=10,
        help="要爬取的评论页数（每页20条，默认10页）"
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="不保存结果到文件"
    )

    args = parser.parse_args()

    print_banner()

    if args.url:
        # 命令行模式
        run(args.url, max_pages=args.pages, save=not args.no_save)
    else:
        # 交互式模式
        url = input("\n🔗 请输入B站视频链接: ").strip()
        if not url:
            print("❌ 链接不能为空！")
            sys.exit(1)

        print("\n📏 请选择要爬取的评论页数（每页约20条评论）:")
        print("   1 - 少量（3页，约60条评论，速度快）")
        print("   2 - 中等（10页，约200条评论，推荐）")
        print("   3 - 大量（20页，约400条评论）")
        choice = input("请选择 (1/2/3，默认2): ").strip() or "2"
        page_map = {"1": 3, "2": 10, "3": 20}
        max_pages = page_map.get(choice, 10)

        run(url, max_pages=max_pages)


if __name__ == "__main__":
    main()
