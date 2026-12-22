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

## 运行
双击 `启动系统.bat`，或：
```
py -3.12 -m streamlit run app.py
```