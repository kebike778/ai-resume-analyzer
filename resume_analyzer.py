#!/usr/bin/env python3
"""AI 简历解析助手 — 命令行版。"""

import sys
from datetime import datetime
from pathlib import Path

from qwen_client import chat

REPORT_FILE = Path("analysis_report.txt")

EXTRACT_JD_PROMPT = """你是一名专业的 HR 与技术招聘分析师。请仔细阅读以下岗位 JD，提取并分类关键词。

要求：
1. 硬技能：编程语言、框架、工具、技术栈、证书等可量化技能
2. 软技能：沟通、协作、领导力、学习能力等
3. 经验要求：工作年限、行业背景、项目经验、学历等

请严格按以下 JSON 格式输出，不要添加 markdown 代码块或其他说明：
{{
  "hard_skills": ["技能1", "技能2"],
  "soft_skills": ["技能1", "技能2"],
  "experience_requirements": ["要求1", "要求2"]
}}

岗位 JD：
{jd}
"""

OPTIMIZE_PROMPT = """你是一名资深简历顾问。请根据岗位 JD 关键词和候选人现有技能，给出具体、可操作的简历优化建议。

要求：
1. 分析匹配度：哪些技能已覆盖、哪些缺失、哪些可强调
2. 给出 3-5 条具体优化建议（如何改写经历、突出哪些关键词、补充哪些表述）
3. 如有明显短板，给出弥补思路
4. 语言简洁专业，使用中文

岗位 JD 关键词：
{keywords}

候选人掌握的技能：
{user_skills}

请输出结构化的优化建议。"""

COMPARE_JD_PROMPT = """你是一名资深职业顾问。候选人同时关注多个岗位，请根据各岗位 JD 关键词与候选人技能进行对比分析。

要求：
1. 为每个岗位给出匹配度分数（0-100 百分制）
2. 按匹配度从高到低排名
3. 分析每个岗位的优势匹配点与主要差距
4. 给出综合推荐（最推荐哪个岗位、原因、备选方案）
5. 语言简洁专业，使用中文，结构化输出

{jd_blocks}

候选人掌握的技能：
{user_skills}
"""

SCORE_RESUME_PROMPT = """你是一名专业 HR 与简历评估专家。请根据岗位 JD 和候选人简历，给出匹配度评估。

要求：
1. 给出 0-100 的匹配度分数（百分制，整数）
2. 一句话总结匹配情况
3. 列出主要优势（2-4 条）与主要不足（2-4 条）
4. 给出 2-3 条改进建议
5. 一段 100-200 字的详细点评
6. 严格按以下 JSON 格式输出，不要添加 markdown 代码块或其他说明：
{{
  "score": 85,
  "summary": "一句话总结",
  "strengths": ["优势1", "优势2"],
  "weaknesses": ["不足1", "不足2"],
  "suggestions": ["建议1", "建议2"],
  "detailed_review": "详细点评段落"
}}

岗位 JD：
{jd}

候选人简历：
{resume}
"""


def read_multiline(prompt: str) -> str:
    """读取多行输入，空行结束。"""
    print(prompt)
    print("（输入完成后按 Enter 留空一行结束）")
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "" and lines:
            break
        if line.strip() != "" or not lines:
            lines.append(line)
    return "\n".join(lines).strip()


def read_choice(prompt: str, valid: set[str]) -> str:
    """读取菜单选项。"""
    while True:
        try:
            choice = input(prompt).strip()
        except EOFError:
            return "0"
        if choice in valid:
            return choice
        print(f"无效选项，请输入 {' / '.join(sorted(valid))}")


def save_report(report: str) -> None:
    """将分析结果保存到 analysis_report.txt。"""
    REPORT_FILE.write_text(report, encoding="utf-8")
    print(f"\n报告已保存至：{REPORT_FILE.resolve()}")


def build_report_header(mode: str) -> str:
    """生成报告头部。"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"{'=' * 60}\nAI 简历解析助手 — 分析报告\n功能：{mode}\n生成时间：{now}\n{'=' * 60}\n"


def extract_jd_keywords(jd: str) -> str:
    """从 JD 中提取关键词。"""
    messages = [
        {
            "role": "system",
            "content": "你是招聘分析专家，擅长从 JD 中提取结构化关键词，只输出合法 JSON。",
        },
        {"role": "user", "content": EXTRACT_JD_PROMPT.format(jd=jd)},
    ]
    return chat(messages, temperature=0.3)


def get_resume_suggestions(keywords: str, user_skills: str) -> str:
    """根据 JD 关键词和用户技能生成简历优化建议。"""
    messages = [
        {
            "role": "system",
            "content": "你是资深简历顾问，给出专业、可执行的优化建议。",
        },
        {
            "role": "user",
            "content": OPTIMIZE_PROMPT.format(keywords=keywords, user_skills=user_skills),
        },
    ]
    return chat(messages, temperature=0.7)


def compare_jds(jd_entries: list[tuple[str, str]], user_skills: str) -> str:
    """对比多个 JD 与候选人技能的匹配度。"""
    blocks = []
    for title, keywords in jd_entries:
        blocks.append(f"【{title}】\n关键词：\n{keywords}")
    jd_blocks = "\n\n".join(blocks)

    messages = [
        {
            "role": "system",
            "content": "你是职业顾问，擅长多岗位对比分析与匹配度评估。",
        },
        {
            "role": "user",
            "content": COMPARE_JD_PROMPT.format(jd_blocks=jd_blocks, user_skills=user_skills),
        },
    ]
    return chat(messages, temperature=0.5)


def score_resume(jd: str, resume: str) -> str:
    """对简历与 JD 的匹配度打分。"""
    messages = [
        {
            "role": "system",
            "content": "你是 HR 评估专家，客观公正地评估简历与岗位的匹配度，只输出合法 JSON。",
        },
        {
            "role": "user",
            "content": SCORE_RESUME_PROMPT.format(jd=jd, resume=resume),
        },
    ]
    return chat(messages, temperature=0.3)


def format_score_result(raw: str) -> str:
    """将打分 JSON 格式化为可读报告。"""
    import json

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return raw

    lines = [
        f"匹配度分数：{data.get('score', 'N/A')} / 100",
        f"总结：{data.get('summary', '')}",
        "",
        "主要优势：",
    ]
    for item in data.get("strengths", []):
        lines.append(f"  · {item}")
    lines.append("")
    lines.append("主要不足：")
    for item in data.get("weaknesses", []):
        lines.append(f"  · {item}")
    lines.append("")
    lines.append("改进建议：")
    for item in data.get("suggestions", []):
        lines.append(f"  · {item}")
    lines.append("")
    lines.append("详细点评：")
    lines.append(data.get("detailed_review", ""))
    return "\n".join(lines)


def run_optimize_mode() -> None:
    """功能 1：单 JD 简历优化建议。"""
    print("\n" + "-" * 50)
    print("  功能 1：简历优化建议")
    print("-" * 50)

    jd = read_multiline("\n【步骤 1/3】请输入岗位 JD 内容：")
    if not jd:
        print("错误：JD 内容不能为空。", file=sys.stderr)
        return

    print("\n正在分析 JD 关键词，请稍候...")
    try:
        keywords = extract_jd_keywords(jd)
    except Exception as exc:
        print(f"错误：JD 分析失败 — {exc}", file=sys.stderr)
        return

    print("\n" + "-" * 50)
    print("【步骤 2/3】JD 关键词提取结果")
    print("-" * 50)
    print(keywords)

    user_skills = read_multiline("\n【步骤 3/3】请输入您掌握的技能（可含项目经历摘要）：")
    if not user_skills:
        print("错误：技能内容不能为空。", file=sys.stderr)
        return

    print("\n正在生成简历优化建议，请稍候...")
    try:
        suggestions = get_resume_suggestions(keywords, user_skills)
    except Exception as exc:
        print(f"错误：建议生成失败 — {exc}", file=sys.stderr)
        return

    print("\n" + "=" * 50)
    print("  简历优化建议")
    print("=" * 50)
    print(suggestions)

    report = build_report_header("简历优化建议")
    report += f"\n【原始 JD】\n{jd}\n\n"
    report += f"【JD 关键词】\n{keywords}\n\n"
    report += f"【候选人技能】\n{user_skills}\n\n"
    report += f"【优化建议】\n{suggestions}\n"
    save_report(report)


def run_compare_mode() -> None:
    """功能 2：多 JD 对比分析。"""
    print("\n" + "-" * 50)
    print("  功能 2：多 JD 对比分析")
    print("-" * 50)

    count = read_choice("\n请输入要对比的 JD 数量（2 或 3）：", {"2", "3"})
    jd_count = int(count)

    jd_raw_list: list[tuple[str, str]] = []
    for i in range(1, jd_count + 1):
        jd_text = read_multiline(
            f"\n【岗位 {i}】请输入 JD 内容（第一行可写岗位名称，便于区分）："
        )
        if not jd_text:
            print(f"错误：岗位 {i} 的 JD 不能为空。", file=sys.stderr)
            return
        first_line = jd_text.split("\n", 1)[0].strip()
        title = first_line[:30] if first_line else f"岗位 {i}"
        jd_raw_list.append((title, jd_text))

    user_skills = read_multiline("\n请输入您掌握的技能（可含项目经历摘要）：")
    if not user_skills:
        print("错误：技能内容不能为空。", file=sys.stderr)
        return

    jd_entries: list[tuple[str, str]] = []
    report = build_report_header("多 JD 对比分析")
    report += f"\n【候选人技能】\n{user_skills}\n"

    for title, jd_text in jd_raw_list:
        print(f"\n正在分析【{title}】关键词，请稍候...")
        try:
            keywords = extract_jd_keywords(jd_text)
        except Exception as exc:
            print(f"错误：【{title}】分析失败 — {exc}", file=sys.stderr)
            return
        jd_entries.append((title, keywords))
        print(f"\n--- 【{title}】关键词 ---")
        print(keywords)
        report += f"\n【{title} — 原始 JD】\n{jd_text}\n"
        report += f"\n【{title} — 关键词】\n{keywords}\n"

    print("\n正在对比分析各岗位匹配度，请稍候...")
    try:
        comparison = compare_jds(jd_entries, user_skills)
    except Exception as exc:
        print(f"错误：对比分析失败 — {exc}", file=sys.stderr)
        return

    print("\n" + "=" * 50)
    print("  多 JD 对比分析结果")
    print("=" * 50)
    print(comparison)

    report += f"\n【对比分析结果】\n{comparison}\n"
    save_report(report)


def run_score_mode() -> None:
    """功能 3：简历匹配度打分。"""
    print("\n" + "-" * 50)
    print("  功能 3：简历匹配度打分")
    print("-" * 50)

    jd = read_multiline("\n【步骤 1/2】请输入岗位 JD 内容：")
    if not jd:
        print("错误：JD 内容不能为空。", file=sys.stderr)
        return

    resume = read_multiline("\n【步骤 2/2】请输入简历内容：")
    if not resume:
        print("错误：简历内容不能为空。", file=sys.stderr)
        return

    print("\n正在评估简历匹配度，请稍候...")
    try:
        raw_score = score_resume(jd, resume)
    except Exception as exc:
        print(f"错误：评分失败 — {exc}", file=sys.stderr)
        return

    formatted = format_score_result(raw_score)

    print("\n" + "=" * 50)
    print("  简历匹配度评估")
    print("=" * 50)
    print(formatted)

    report = build_report_header("简历匹配度打分")
    report += f"\n【岗位 JD】\n{jd}\n\n"
    report += f"【简历内容】\n{resume}\n\n"
    report += f"【评估结果】\n{formatted}\n"
    save_report(report)


def print_menu() -> None:
    print("\n请选择功能：")
    print("  1. 简历优化建议（单 JD）")
    print("  2. 多 JD 对比分析")
    print("  3. 简历匹配度打分")
    print("  0. 退出")


def main() -> None:
    print("=" * 50)
    print("  AI 简历解析助手")
    print("=" * 50)

    while True:
        print_menu()
        choice = read_choice("请输入选项编号：", {"0", "1", "2", "3"})

        if choice == "0":
            print("\n再见！")
            break
        if choice == "1":
            run_optimize_mode()
        elif choice == "2":
            run_compare_mode()
        elif choice == "3":
            run_score_mode()

        print("\n完成。")


if __name__ == "__main__":
    main()
