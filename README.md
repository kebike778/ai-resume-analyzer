# 📋 AI 简历解析助手

基于通义千问大模型，智能分析岗位 JD，帮你优化简历、对比岗位、模拟面试。

## 功能

| 功能 | 说明 |
|------|------|
| 📝 **简历优化建议** | 输入 JD → AI 提取关键词 → 生成针对性优化建议 |
| ⚖️ **多 JD 对比分析** | 同时输入 2-3 个岗位，AI 对比匹配度并推荐 |
| 🎯 **简历匹配度打分** | 输入简历 + JD → AI 给出 0-100 匹配度评分 |
| 🎤 **面试题生成** | 根据 JD 自动生成 5 道面试题（含答题思路） |
| 🏢 **岗位推荐** | 输入技能背景，AI 推荐适合的岗位方向 |
| 📄 **PDF 简历解析** | 直接上传 PDF 简历，自动读取内容分析 |
| 📋 **历史记录** | 分析结果自动保存，随时查看 |

## 技术栈

- Python 3.12
- Streamlit（网页界面）
- 通义千问 API（AI 能力）
- pdfplumber（PDF 解析）
- Zeabur（部署）

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API 密钥
# 在项目目录创建 .env 文件，写入：
DASHSCOPE_API_KEY=你的密钥

# 3. 运行
streamlit run streamlit_app.py
```

## 在线体验

[👉 点此访问]（部署后填入链接）

## 项目结构

```
project-resume-analyzer/
├── streamlit_app.py    # 网页应用主程序
├── resume_analyzer.py  # 核心业务逻辑
├── qwen_client.py      # 通义千问 API 封装
├── requirements.txt    # 依赖列表
└── .env               # API 密钥（不上传到 GitHub）
```
