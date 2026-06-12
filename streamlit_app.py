"""AI 简历解析助手 — Streamlit 网页版（完整功能版 + 演示模式）。"""

import json
import os
import random
from datetime import datetime

import streamlit as st

from resume_analyzer import (
    build_report_header,
    compare_jds,
    extract_jd_keywords,
    format_score_result,
    get_resume_suggestions,
    score_resume,
)

# ── 演示模式检测 ──────────────────────────────────────────
try:
    from qwen_client import get_api_key
    try:
        get_api_key()
        DEMO_MODE = False
    except ValueError:
        DEMO_MODE = True
except ImportError:
    DEMO_MODE = True

# ── 页面配置 ──────────────────────────────────────────────
st.set_page_config(
    page_title="AI 简历解析助手",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 暖色调主题 CSS ────────────────────────────────────────
st.markdown(
    """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700&display=swap');
    html, body, [class*="css"] { font-family: 'Noto Sans SC', sans-serif; }
    .stApp { background: linear-gradient(160deg, #FFF9F5 0%, #FFE8D6 45%, #FFDAB9 100%); }
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #FFF3E8 0%, #FFE0C2 100%); border-right: 1px solid #F5C49A; }
    [data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }
    .main-header {
        background: linear-gradient(135deg, #E8651A 0%, #F4A261 100%);
        padding: 1.8rem 2rem; border-radius: 16px; color: white;
        margin-bottom: 1.5rem; box-shadow: 0 4px 20px rgba(232, 101, 26, 0.25);
    }
    .main-header h1 { margin: 0; font-size: 1.9rem; font-weight: 700; color: white !important; }
    .main-header p { margin: 0.4rem 0 0; opacity: 0.92; font-size: 0.95rem; color: #FFF5EE !important; }
    .result-box {
        background: #FFFAF5; border: 1px solid #F5C49A; border-left: 4px solid #E8651A;
        border-radius: 12px; padding: 1.2rem 1.5rem; margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(232, 101, 26, 0.08);
    }
    .score-card {
        background: linear-gradient(135deg, #E8651A 0%, #F4A261 100%);
        border-radius: 16px; padding: 1.5rem; text-align: center; color: white;
        box-shadow: 0 4px 16px rgba(232, 101, 26, 0.3);
    }
    .score-number { font-size: 3.5rem; font-weight: 700; line-height: 1; }
    .score-label { font-size: 0.9rem; opacity: 0.9; margin-top: 0.3rem; }
    div[data-testid="stTabs"] button[data-baseweb="tab"] { font-weight: 500; font-size: 1rem; padding: 0.6rem 1.2rem; }
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] { color: #E8651A !important; border-bottom-color: #E8651A !important; }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #E8651A 0%, #F4A261 100%);
        border: none; border-radius: 10px; font-weight: 600;
        padding: 0.55rem 2rem; transition: opacity 0.2s;
    }
    .stButton > button[kind="primary"]:hover { opacity: 0.88; border: none; color: white; }
    .sidebar-title { color: #C44D00; font-weight: 700; font-size: 1.1rem; margin-bottom: 0.5rem; }
    .sidebar-section {
        background: rgba(255,255,255,0.55); border-radius: 10px;
        padding: 0.8rem 1rem; margin-bottom: 0.8rem; border: 1px solid #F5C49A;
    }
    .stDownloadButton > button {
        background: #FFF3E8; color: #C44D00; border: 1.5px solid #E8651A;
        border-radius: 10px; font-weight: 600;
    }
    .stDownloadButton > button:hover { background: #FFE8D6; color: #C44D00; border-color: #E8651A; }
</style>
""",
    unsafe_allow_html=True,
)

# ── 历史记录管理 ──────────────────────────────────────────
HISTORY_FILE = "history.json"


def load_history() -> list:
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []


def save_to_history(entry: dict) -> None:
    history = load_history()
    entry["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    history.insert(0, entry)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[:50], f, ensure_ascii=False, indent=2)


# ── 面试题缓存 ────────────────────────────────────────────
_INTERVIEW_CACHE: dict[str, str] = {}


def generate_interview_questions(jd_text: str) -> str:
    """AI 根据 JD 生成面试题，带缓存避免重复调用。"""
    if jd_text in _INTERVIEW_CACHE:
        return _INTERVIEW_CACHE[jd_text]
    from qwen_client import call_ai

    prompt = f"""你是一个经验丰富的面试官。根据以下岗位 JD，生成 5 道面试题：

要求：
- 3 道技术题（考察硬技能）
- 2 道行为题（考察软素质）
- 每道题附 1-2 句「答题思路」提示

JD：
{jd_text}

请用以下格式输出：
**第1题（技术）**：题目
📌 答题思路：...

**第2题（技术）**：...
"""
    result = call_ai(prompt)
    _INTERVIEW_CACHE[jd_text] = result
    return result


# ── PDF 解析 ─────────────────────────────────────────────
def parse_pdf(file_bytes: bytes) -> str:
    """用 pdfplumber 解析 PDF，返回文本内容。"""
    import io
    import pdfplumber

    text_parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
    return "\n".join(text_parts)


# ── 渲染函数 ──────────────────────────────────────────────

def render_header() -> None:
    st.markdown(
        """
<div class="main-header">
    <h1>📋 AI 简历解析助手</h1>
    <p>基于通义千问 · 智能提取 JD 关键词 · 简历优化 · 多岗对比 · 匹配度评分 · 面试题生成 · 岗位推荐</p>
</div>
""",
        unsafe_allow_html=True,
    )
    if DEMO_MODE:
        st.info("🌐 当前为**演示模式**，展示示例数据。配置自己的 API Key 后可获得真实 AI 分析结果。")


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown('<p class="sidebar-title">📖 功能介绍</p>', unsafe_allow_html=True)

        st.markdown(
            """
<div class="sidebar-section">
<b>📝 简历优化建议</b><br>
<small>输入单个岗位 JD 和您的技能，AI 提取硬技能、软技能、经验要求，并给出针对性的简历优化建议。</small>
</div>

<div class="sidebar-section">
<b>⚖️ 多 JD 对比分析</b><br>
<small>同时输入 2–3 个岗位 JD，分别提取关键词后对比分析，找出与您最匹配的岗位并给出推荐。</small>
</div>

<div class="sidebar-section">
<b>🎯 简历匹配度打分</b><br>
<small>输入完整简历和目标 JD，AI 给出 0–100 分匹配度评分，并附优势、不足与改进建议。</small>
</div>

<div class="sidebar-section">
<b>🎤 面试题生成</b><br>
<small>在单 JD 优化结果中点击「生成面试题」，AI 根据 JD 自动生成 5 道面试题（3技术+2行为）。</small>
</div>

<div class="sidebar-section">
<b>🏢 岗位推荐</b><br>
<small>输入您的技能和经验，AI 推荐适合您投递的岗位类型和方向。</small>
</div>
""",
            unsafe_allow_html=True,
        )

        # ── 历史记录 ──────────────────────────────────────
        st.divider()
        st.markdown("**📋 历史记录**")
        history = load_history()
        if history:
            for i, entry in enumerate(history[:10]):
                label = entry.get("label", "分析记录")
                ts = entry.get("timestamp", "")
                if st.button(f"{ts} — {label}", key=f"hist_{i}", use_container_width=True):
                    st.session_state["history_view"] = entry
            if st.button("🗑️ 清空历史", key="clear_hist"):
                if os.path.exists(HISTORY_FILE):
                    os.remove(HISTORY_FILE)
                st.rerun()
        else:
            st.caption("暂无历史记录")

        st.divider()
        if DEMO_MODE:
            st.warning("🔄 演示模式 — 显示示例数据\n配置 API Key 后获得真实分析")
        else:
            st.success("✅ API 密钥已配置，使用真实 AI 分析")

    # ── 在侧边栏底部展示历史详情 ──────────────────────────
    if "history_view" in st.session_state and st.session_state["history_view"]:
        entry = st.session_state["history_view"]
        with st.expander(f"📄 {entry.get('label','')}", expanded=True):
            st.json(entry.get("data", {}))
            if st.button("关闭详情"):
                st.session_state["history_view"] = None
                st.rerun()


def show_report_section(report: str, filename: str = "analysis_report.txt") -> None:
    """在页面展示完整报告并提供下载按钮。"""
    st.divider()
    with st.expander("📄 查看完整报告", expanded=False):
        st.text(report)
    st.download_button(
        label="📥 下载报告",
        data=report.encode("utf-8"),
        file_name=filename,
        mime="text/plain; charset=utf-8",
        type="primary",
        use_container_width=True,
    )


def parse_score_json(raw: str) -> dict | None:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


# ── Tab 1: 简历优化（含面试题生成）────────────────────────

def tab_optimize() -> None:
    st.markdown("#### 单 JD 简历优化")
    st.caption("输入目标岗位 JD 和您掌握的技能，获取 AI 优化建议")

    col1, col2 = st.columns(2)
    with col1:
        jd = st.text_area(
            "岗位 JD",
            height=220,
            placeholder="粘贴完整的岗位描述…",
            key="opt_jd",
        )
    with col2:
        user_skills = st.text_area(
            "您的技能 / 经历",
            height=220,
            placeholder="列出技术栈、项目经历、工作年限等…",
            key="opt_skills",
        )

    if st.button("🚀 开始分析", key="opt_btn", type="primary"):
        if not jd.strip():
            st.warning("请输入岗位 JD")
            return
        if not user_skills.strip():
            st.warning("请输入您的技能")
            return

        try:
            with st.spinner("正在提取 JD 关键词…"):
                keywords = extract_jd_keywords(jd.strip())

            st.success("关键词提取完成")
            with st.expander("🔑 JD 关键词", expanded=True):
                st.code(keywords, language="json")

            with st.spinner("正在生成优化建议…"):
                suggestions = get_resume_suggestions(keywords, user_skills.strip())

            st.markdown("##### 💡 优化建议")
            st.markdown(suggestions)

            report = build_report_header("简历优化建议")
            report += f"\n【原始 JD】\n{jd.strip()}\n\n"
            report += f"【JD 关键词】\n{keywords}\n\n"
            report += f"【候选人技能】\n{user_skills.strip()}\n\n"
            report += f"【优化建议】\n{suggestions}\n"
            show_report_section(report, "resume_optimize_report.txt")

            # ── 保存历史 ──────────────────────────────────
            save_to_history({
                "label": "简历优化",
                "data": {
                    "jd_preview": jd.strip()[:80] + ("…" if len(jd.strip()) > 80 else ""),
                    "type": "单 JD 优化",
                },
            })

            # ── 面试题生成按钮 ────────────────────────────
            st.divider()
            st.markdown("##### 🎤 面试题生成")
            st.caption("根据此 JD 生成面试题，提前准备面试")
            if st.button("🎤 生成面试题", key="interview_btn", type="primary"):
                with st.spinner("AI 正在生成面试题…"):
                    questions = generate_interview_questions(jd.strip())
                st.markdown(questions)

                save_to_history({
                    "label": "面试题",
                    "data": {
                        "jd_preview": jd.strip()[:80] + ("…" if len(jd.strip()) > 80 else ""),
                        "type": "面试题",
                    },
                })

        except Exception as exc:
            st.error(f"分析失败：{exc}")


# ── Tab 2: 多 JD 对比 ────────────────────────────────────

def tab_compare() -> None:
    st.markdown("#### 多 JD 对比分析")
    st.caption("对比 2–3 个岗位，找出与您最匹配的职位")

    jd_count = st.selectbox("对比岗位数量", [2, 3], key="cmp_count")
    user_skills = st.text_area(
        "您的技能 / 经历",
        height=120,
        placeholder="列出技术栈、项目经历、工作年限等…",
        key="cmp_skills",
    )

    jd_inputs: list[tuple[str, str]] = []
    cols = st.columns(jd_count)
    for i in range(jd_count):
        with cols[i]:
            title = st.text_input(f"岗位 {i + 1} 名称", value=f"岗位 {i + 1}", key=f"cmp_title_{i}")
            jd_text = st.text_area(
                f"岗位 {i + 1} JD",
                height=180,
                placeholder="粘贴 JD 内容…",
                key=f"cmp_jd_{i}",
            )
            jd_inputs.append((title.strip() or f"岗位 {i + 1}", jd_text))

    if st.button("🚀 开始对比", key="cmp_btn", type="primary"):
        if not user_skills.strip():
            st.warning("请输入您的技能")
            return
        for idx, (title, text) in enumerate(jd_inputs, 1):
            if not text.strip():
                st.warning(f"请输入【{title}】的 JD 内容")
                return

        try:
            jd_entries: list[tuple[str, str]] = []
            report = build_report_header("多 JD 对比分析")
            report += f"\n【候选人技能】\n{user_skills.strip()}\n"

            progress = st.progress(0, text="正在分析各岗位关键词…")
            for i, (title, jd_text) in enumerate(jd_inputs):
                keywords = extract_jd_keywords(jd_text.strip())
                jd_entries.append((title, keywords))
                progress.progress((i + 1) / (len(jd_inputs) + 1), text=f"已完成【{title}】关键词提取")
                with st.expander(f"🔑 【{title}】关键词", expanded=False):
                    st.code(keywords, language="json")
                report += f"\n【{title} — 原始 JD】\n{jd_text.strip()}\n"
                report += f"\n【{title} — 关键词】\n{keywords}\n"

            with st.spinner("正在对比分析各岗位匹配度…"):
                comparison = compare_jds(jd_entries, user_skills.strip())
            progress.progress(1.0, text="分析完成")

            st.markdown("##### ⚖️ 对比分析结果")
            st.markdown(comparison)

            report += f"\n【对比分析结果】\n{comparison}\n"
            show_report_section(report, "jd_compare_report.txt")

            save_to_history({
                "label": "多 JD 对比",
                "data": {
                    "jd_count": jd_count,
                    "titles": [t for t, _ in jd_inputs],
                    "type": "多 JD 对比",
                },
            })

        except Exception as exc:
            st.error(f"对比分析失败：{exc}")


# ── Tab 3: 简历匹配度打分 ────────────────────────────────

def tab_score() -> None:
    st.markdown("#### 简历匹配度打分")
    st.caption("输入简历和目标 JD，获取百分制匹配度评分与详细点评")

    col1, col2 = st.columns(2)
    with col1:
        jd = st.text_area("岗位 JD", height=220, placeholder="粘贴目标岗位 JD…", key="score_jd")
    with col2:
        resume_text = st.text_area(
            "简历内容",
            height=220,
            placeholder="粘贴完整简历…",
            key="score_resume",
        )
        # ── PDF 上传 ──────────────────────────────────────
        uploaded_file = st.file_uploader(
            "或上传 PDF 简历",
            type=["pdf"],
            key="pdf_uploader",
        )
        if uploaded_file is not None:
            with st.spinner("正在解析 PDF…"):
                try:
                    pdf_text = parse_pdf(uploaded_file.read())
                    if pdf_text.strip():
                        resume_text = pdf_text
                        st.success(f"✅ 已解析 PDF（{len(pdf_text)} 字符）")
                    else:
                        st.warning("⚠️ PDF 内容为空，请手动输入")
                except ImportError:
                    st.error("需要安装 pdfplumber：pip install pdfplumber")
                except Exception as e:
                    st.error(f"PDF 解析失败：{e}")

    if st.button("🚀 开始评分", key="score_btn", type="primary"):
        if not jd.strip():
            st.warning("请输入岗位 JD")
            return
        if not resume_text.strip():
            st.warning("请输入简历内容或上传 PDF")
            return

        try:
            with st.spinner("正在评估简历匹配度…"):
                raw_score = score_resume(jd.strip(), resume_text.strip())

            data = parse_score_json(raw_score)
            formatted = format_score_result(raw_score)

            if data and "score" in data:
                score_val = data["score"]
                st.markdown(
                    f"""
<div class="score-card">
    <div class="score-number">{score_val}</div>
    <div class="score-label">匹配度 / 100</div>
</div>
""",
                    unsafe_allow_html=True,
                )
                if data.get("summary"):
                    st.info(f"📌 {data['summary']}")

                detail_cols = st.columns(2)
                with detail_cols[0]:
                    st.markdown("**✅ 主要优势**")
                    for item in data.get("strengths", []):
                        st.markdown(f"- {item}")
                with detail_cols[1]:
                    st.markdown("**⚠️ 主要不足**")
                    for item in data.get("weaknesses", []):
                        st.markdown(f"- {item}")

                if data.get("suggestions"):
                    st.markdown("**💡 改进建议**")
                    for item in data["suggestions"]:
                        st.markdown(f"- {item}")

                if data.get("detailed_review"):
                    st.markdown("**📝 详细点评**")
                    st.markdown(data["detailed_review"])
            else:
                st.markdown(formatted)

            report = build_report_header("简历匹配度打分")
            report += f"\n【岗位 JD】\n{jd.strip()}\n\n"
            report += f"【简历内容】\n{resume_text.strip()}\n\n"
            report += f"【评估结果】\n{formatted}\n"
            show_report_section(report, "resume_score_report.txt")

            save_to_history({
                "label": "简历打分",
                "data": {
                    "jd_preview": jd.strip()[:80] + ("…" if len(jd.strip()) > 80 else ""),
                    "score": data.get("score") if data else None,
                    "type": "简历打分",
                },
            })

        except Exception as exc:
            st.error(f"评分失败：{exc}")


# ── Tab 4: 岗位推荐 ──────────────────────────────────────

def tab_recommend() -> None:
    st.markdown("#### 🏢 岗位推荐")
    st.caption("根据您的技能和经验，AI 推荐适合您投递的岗位方向")

    col1, col2 = st.columns(2)
    with col1:
        skills_input = st.text_area(
            "您的技能",
            height=150,
            placeholder="例：Python基础、了解API调用、会用AI编程工具、会基础数据分析…",
            key="rec_skills",
        )
    with col2:
        background = st.text_area(
            "您的背景",
            height=150,
            placeholder="例：大专机械专业、自学AI应用、正在找实习…",
            key="rec_bg",
        )
        target = st.text_input(
            "目标方向（可选）",
            placeholder="如：AI应用、测试、硬件…不填则AI自动推荐",
            key="rec_target",
        )

    if st.button("🚀 开始推荐", key="rec_btn", type="primary"):
        if not skills_input.strip():
            st.warning("请至少输入您的技能")
            return

        try:
            from qwen_client import call_ai

            target_str = f"\n目标方向：{target.strip()}" if target.strip() else ""
            prompt = f"""你是一个职业规划顾问。根据以下信息，推荐适合候选人的岗位方向。

技能：{skills_input.strip()}
背景：{background.strip()}{target_str}

请按以下格式输出：

## 推荐岗位（Top 3）
1. **岗位名称** — 推荐理由
2. **岗位名称** — 推荐理由
3. **岗位名称** — 推荐理由

## 匹配度分析
简要分析每个岗位的匹配度与差距。

## 学习建议
接下来 2-4 周应该优先补齐哪些技能。

## 投递策略
建议在哪些平台搜索、关键词是什么、预期薪资范围。
"""
            with st.spinner("AI 正在分析推荐…"):
                result = call_ai(prompt)

            st.markdown("##### 🎯 推荐结果")
            st.markdown(result)

            report = build_report_header("岗位推荐")
            report += f"\n【技能】\n{skills_input.strip()}\n\n"
            report += f"【背景】\n{background.strip()}\n\n"
            report += f"【推荐结果】\n{result}\n"
            show_report_section(report, "job_recommend_report.txt")

            save_to_history({
                "label": "岗位推荐",
                "data": {
                    "skills_preview": skills_input.strip()[:60] + ("…" if len(skills_input.strip()) > 60 else ""),
                    "type": "岗位推荐",
                },
            })

        except Exception as exc:
            st.error(f"推荐失败：{exc}")


# ── 主程序 ────────────────────────────────────────────────

def main() -> None:
    render_sidebar()
    render_header()

    tab1, tab2, tab3, tab4 = st.tabs([
        "📝 简历优化",
        "⚖️ 多 JD 对比",
        "🎯 匹配度打分",
        "🏢 岗位推荐",
    ])

    with tab1:
        tab_optimize()
    with tab2:
        tab_compare()
    with tab3:
        tab_score()
    with tab4:
        tab_recommend()

    st.divider()
    st.caption(f"AI 简历解析助手 · 通义千问 qwen-turbo · {datetime.now().year}")


if __name__ == "__main__":
    main()
