# 招聘数据智能问数系统

大模型驱动的招聘数据智能问数系统（毕业设计）。用户以中文提问，系统自动生成 SQL 查询招聘数据库，返回结果、图表与结论。

## 技术栈
- Python 3.12
- Streamlit（界面）
- pandas / pyecharts（数据与可视化）
- 大语言模型 API + NL2SQL（核心引擎，开发中）

## 数据
- 数据源：jobsearchradar（中国校招 / 实习 / 社招岗位，每日更新）；获取：`jobradar update --jobs-only`
- 技能词典 `data/skills.json`（23 技能 + 别名）、公开 JD `data/jds.json`（10 条）——复制自 `jd_kb/skills_public.json` 与 `jd_kb/jds_public.json`（公开副本，2027-01-02，只含公开字段，见 data/README.md）

## 功能
- 🏠 数据预览：岗位表格、可点击投递链接、单选行详情卡片、宽度滑块、更新数据按钮
- 🎯 求职匹配（v0）：硬条件筛选 + 关键词打分 → Top-K + 分数 + 命中理由；含「技能标签分权重」滑条（0=关闭）
- 💬 智能问数、📊 分析看板：开发中

## 人岗匹配 v0
- 核心：`matcher.py`（硬条件筛选 + 关键词打分 + 排序）
- 打分权重：方向关键词 3.0 + 技能 2.0 + 新鲜度 1.0
- 关键词匹配：ASCII 词边界（含下划线、大小写不敏感）；中文子串 + 最长匹配去重叠
- 学历匹配：候选人"不限"=不限制；岗位多值取最低要求
- 技能标签分（衔接点，默认关闭）：`matcher.match(profile, skill_tag_weight=w)`，或页面滑条；先在全词典上做 span 最长匹配、再与候选人技能 id 取交集计分（标题命中 2.0、仅类别/部门命中 1.0，取最高不累加）；候选技能词典未覆盖的（如 PyTorch/TensorFlow）记入覆盖缺口；候选人技能映射同时支持词典 name 与别名；页面会提示未覆盖的候选技能缺口

## 评测
```
py -3.12 eval_match.py                 # 人岗匹配消融（A 时间 vs B 打分，同 K）+ 可选 --ground-truth
py -3.12 eval_skill_tags.py            # JD → 技能标签（职责+要求=核心、加分项=加分）→ examples/skill_labels_eval.md
py -3.12 eval_skill_ablation.py        # 技能标签分消融（weight 0.5/1.0/2.0，id 作 key）→ examples/skill_ablation.md
py -3.12 test_skill_tags.py            # 回归用例（span 匹配/ASCII 边界/中文最长匹配）
```

## 消融结果（4 画像，本地正例召回未评估，不能判定增益）
- 画像1/2/3/4：Top-20 与 B 重合 20（0 新增/掉出）——交集口径下技能标签分对 Top-K 集合几乎无影响；仅画像2 排序变化（万辰集团"大数据管培生"因命中技能 bigdata 由 3.0→5.0 升到第 1）
- 覆盖缺口：画像3 `[PyTorch]`、画像4 `[PyTorch, TensorFlow]`

## 性能（实测 2027-01-02 本机）
- 别名正则预编译缓存；技能标签分先在全词典做 span 最长匹配，再与候选人技能 id 取交集（避免子集匹配假阳性）
- 单次 `matcher.match(profile, skill_tag_weight=1.0)` ≈ 3.9s（w=0 ≈ 3.7s；主要耗时在 load_jobs 读 30 万行）
- `eval_skill_ablation.py`（4 画像 × 权重 0.5/1.0/2.0）总耗时 ≈ 34.2s（全词典最长匹配后；优化前 >100s 未完成）

## 运行双击 `启动系统.bat`，或：
```
py -3.12 -m streamlit run app.py
```