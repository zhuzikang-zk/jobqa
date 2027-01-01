# 招聘数据智能问数系统

大模型驱动的招聘数据智能问数系统（毕业设计）。用户以中文提问，系统自动生成 SQL 查询招聘数据库，返回结果、图表与结论。

## 技术栈
- Python 3.12
- Streamlit（界面）
- pandas / pyecharts（数据与可视化）
- 大语言模型 API + NL2SQL（核心引擎，开发中）

## 数据
- 数据源：jobsearchradar（中国校招 / 实习 / 社招岗位，每日更新）
- 获取：`jobradar update --jobs-only`

## 功能
- 🏠 数据预览：岗位表格、可点击投递链接、单选行详情卡片、宽度滑块、更新数据按钮
- 🎯 求职匹配（v0，已实现）：硬条件筛选 + 关键词打分 → Top-K 岗位 + 分数 + 命中理由（不依赖 LLM、不联网）
- 💬 智能问数、📊 分析看板：开发中

## 人岗匹配 v0
- 核心：`matcher.py`（硬条件筛选 + 关键词打分 + 排序）
- 画像 schema：`cities` / `recruit_types` / `degrees` / `direction_keywords` / `skills` / `publish_since` / `top_k`
- 字段映射（jobs.db 实测）：recruit_type = social(社招)/campus(校招)/intern(实习)；degree_min = 本科/硕士/博士等；cities = JSON 数组
- 打分权重：方向关键词 3.0 + 技能 2.0 + 新鲜度 1.0（见 matcher.py 常量注释）
- 关键词匹配规则：ASCII 词用词边界（大小写不敏感，避免 AI 命中 Trainee、RAG 命中 Storage、SQL 命中 NoSQL）；中文用子串 + 最长匹配去重叠（"数据"与"数据分析"同命中只计一次）
- 学历匹配规则：候选人"不限"=不限制学历；岗位多值如"本科/硕士"取最低要求；"本科及以上"按最低等级本科算
- 示例画像：`examples/profile_*.json`（4 个合成画像）

## 评测
```
py -3.12 eval_match.py                        # 跑全部示例画像 → examples/match_eval_example.md
py -3.12 eval_match.py examples/xxx.json      # 只跑指定画像
py -3.12 eval_match.py --ground-truth G.csv   # 传正例 CSV(公司,岗位)，算 Recall/Precision@K（仅本地，不入库）
```
- 消融：A（只看时间倒序）vs B（硬条件 + 关键词打分），同 K 对比
- 输出含：同 K 重合、正例 Recall/Precision@K、人工相关性抽评空表（1-5 分）、snapshot 标识、成功/失败数

## 运行
双击 `启动系统.bat`，或：
```
py -3.12 -m streamlit run app.py
```