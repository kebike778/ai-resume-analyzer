"""通义千问 API 客户端（兼容演示模式）。"""

import json
import os
from typing import Any

import requests
from dotenv import load_dotenv

API_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
DEFAULT_MODEL = "qwen-turbo"


def get_api_key() -> str:
    load_dotenv()
    key = os.getenv("DASHSCOPE_API_KEY") or os.getenv("ASHSCOPE_API_KEY")
    if not key:
        raise ValueError(
            "未找到 API 密钥。请在 .env 中设置 DASHSCOPE_API_KEY=你的密钥"
        )
    return key


def _has_real_key() -> bool:
    try:
        get_api_key()
        return True
    except ValueError:
        return False


def chat(
    messages: list[dict[str, str]],
    *,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
) -> str:
    """调用通义千问对话接口，返回助手回复文本。
    未配置 API Key 时自动返回演示数据。"""
    if not _has_real_key():
        return _demo_chat(messages)

    api_key = get_api_key()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": model,
        "input": {"messages": messages},
        "parameters": {
            "result_format": "message",
            "temperature": temperature,
        },
    }

    response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
    response.raise_for_status()
    data = response.json()

    if "output" not in data or "choices" not in data["output"]:
        raise RuntimeError(f"API 返回格式异常: {json.dumps(data, ensure_ascii=False)}")

    choice = data["output"]["choices"][0]
    message = choice.get("message") or {}
    content = message.get("content")
    if not content:
        raise RuntimeError(f"API 未返回有效内容: {json.dumps(data, ensure_ascii=False)}")
    return content.strip()


def call_ai(prompt: str, model: str = DEFAULT_MODEL) -> str:
    """简易接口：直接传入 prompt 文本，返回 AI 回复。"""
    if not _has_real_key():
        return _demo_call(prompt)
    return chat([{"role": "user", "content": prompt}], model=model)


# ── 演示模式 ──────────────────────────────────────────────

def _demo_chat(messages: list[dict[str, str]]) -> str:
    last_prompt = messages[-1]["content"] if messages else ""
    return _demo_call(last_prompt)


def _demo_call(prompt: str) -> str:
    if "关键词" in prompt:
        return json.dumps({
            "hard_skills": ["Python", "大模型API调用", "Linux", "Streamlit"],
            "soft_skills": ["沟通能力", "学习能力"],
            "experience_requirements": ["有个人项目"],
        }, ensure_ascii=False, indent=2)

    if "对比" in prompt and "岗位" in prompt:
        return """## 对比分析结果

| 维度 | 岗位 A（AI 实习生） | 岗位 B（测试实习生） | 岗位 C（运营实习生） |
|------|-------------------|-------------------|-------------------|
| 硬技能匹配 | ⭐⭐⭐ | ⭐⭐ | ⭐ |
| 软技能匹配 | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐ |
| 经验匹配 | ⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |

**推荐：岗位 A（AI 实习生）**——最符合您的技能方向和发展目标。"""

    if "面试" in prompt:
        return """**第1题（技术）**：请用 Python 写一个函数，从 API 获取数据并解析 JSON 返回。
📌 答题思路：考察 Python 基础 + API 调用能力，注意异常处理。

**第2题（技术）**：你如何优化大模型 API 调用的响应速度？
📌 答题思路：可从缓存、流式输出、模型选择等角度回答。

**第3题（技术）**：描述一次你使用 Linux 命令行解决问题的经历。
📌 答题思路：如果没有实际经历，可以说学习过的命令和用途。

**第4题（行为）**：请分享一次你快速学习新技术的经历。
📌 答题思路：用 STAR 法则（情境-任务-行动-结果）展开。

**第5题（行为）**：如果在项目中遇到不懂的技术，你会怎么做？
📌 答题思路：展示主动学习和解决问题的能力。"""

    if "岗位推荐" in prompt:
        return """## 推荐岗位（Top 3）

1. **AI 应用实习生** — 最适合当前技能方向，上手快，成长空间大
2. **Python 开发实习生** — 技术栈匹配，可深入后端开发
3. **AI 产品助理** — 如果沟通能力强，可往产品方向发展

## 匹配度分析
- AI 应用实习生：匹配度 70%
- Python 开发实习生：匹配度 50%
- AI 产品助理：匹配度 40%

## 学习建议
- 优先完成 1-2 个 AI 项目（可放进作品集）
- 学习 Linux 基本操作和 Streamlit

## 投递策略
- 平台：BOSS 直聘、实习僧
- 关键词：AI 应用实习生、Python 实习生
- 薪资预期：120-200 元/天"""

    if "评分" in prompt or "匹配度" in prompt:
        return json.dumps({
            "score": 68,
            "summary": "您的简历与目标岗位有一定匹配度，但仍需在关键技能上加强。",
            "strengths": ["有 Python 基础", "了解 API 调用概念", "学习意愿强"],
            "weaknesses": ["缺少个人项目经验", "未体现 Linux 技能", "无大模型 API 实际调用经验"],
            "suggestions": ["尽快完成一个 AI 小项目", "在简历中增加项目板块", "突出自学能力和动手能力"],
            "detailed_review": "整体来看，您具备入门的基础条件，但需要在项目经验和技术深度上继续积累。建议优先补齐项目经验，这是面试官最看重的部分。"
        }, ensure_ascii=False)

    return """**简历优化建议报告**

### 一、技能匹配分析
| 类别 | 匹配度 | 说明 |
|------|--------|------|
| 硬技能 | 部分匹配 | Python 和 API 调用有基础，需补充 Streamlit 和 Linux |
| 软技能 | 部分匹配 | 学习能力可进一步突出 |
| 经验要求 | 不匹配 | 需要补充个人项目描述 |

### 二、优化建议
1. **强化 Python 和 API 调用经验** — 在项目经历中加入 API 调用细节
2. **补充个人项目** — 完成 1-2 个小型 AI 项目并写入简历
3. **突出学习能力** — 在自我评价中体现快速学习的能力

### 三、总结
当前简历在技术、经验方面存在短板，建议优先补齐 Python 和 AI 基础，逐步积累项目经验。"""
