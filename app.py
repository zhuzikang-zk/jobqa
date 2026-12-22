# -*- coding: utf-8 -*-
import sqlite3, glob, os, subprocess
import pandas as pd
import streamlit as st

st.set_page_config(page_title="招聘数据智能问数系统", layout="wide")

DB = sorted(glob.glob(os.path.expanduser("~/.cache/jobradar/snapshots/*/jobs.db")))[-1]
JOBRADAR = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python312\Scripts\jobradar.exe")

@st.cache_data(ttl=300)
def load_preview(limit=500):
    con = sqlite3.connect(DB)
    df = pd.read_sql_query("""
        SELECT j.title AS 岗位, c.name AS 公司, j.cities AS 城市,
               j.recruit_type AS 类型, j.degree_min AS 学历,
               j.department AS 部门, j.publish_at AS 发布时间, j.url AS 链接
        FROM job j LEFT JOIN company c ON j.company_id=c.id
        WHERE j.closed_at IS NULL LIMIT ?
    """, con, params=[limit])
    con.close()
    return df

with st.sidebar:
    st.title("🧭 导航")
    page = st.radio("功能", ["🏠 数据预览", "💬 智能问数", "📊 分析看板", "🎯 求职匹配"])
    st.divider()
    if st.button("🔄 更新招聘数据"):
        with st.spinner("更新中（需梯子）..."):
            r = subprocess.run([JOBRADAR, "update", "--jobs-only"], capture_output=True, text=True)
        if r.returncode == 0:
            st.success("更新成功")
            st.cache_data.clear()
        else:
            st.error("更新失败，检查梯子")

if page == "🏠 数据预览":
    st.title("招聘数据智能问数系统（框架版 v0.1）")
    st.caption(f"数据源：{os.path.basename(DB)}")
    con = sqlite3.connect(DB)
    total = con.execute("SELECT COUNT(*) FROM job WHERE closed_at IS NULL").fetchone()[0]
    comp = con.execute("SELECT COUNT(*) FROM company").fetchone()[0]
    con.close()
    c1, c2 = st.columns(2)
    c1.metric("在招岗位", f"{total:,}")
    c2.metric("公司数", f"{comp:,}")
    st.subheader("岗位样例")
    st.dataframe(
        load_preview(),
        column_config={
            "链接": st.column_config.LinkColumn("投递链接", display_text="打开 →")
        },
        width="stretch"
    )

elif page == "💬 智能问数":
    st.title("💬 智能问数")
    q = st.text_input("用中文提问（例：上海有多少数据分析岗位？）")
    if st.button("查询"):
        st.info("问数引擎开发中——框架已通，下一步接入大模型 NL2SQL。")

elif page == "📊 分析看板":
    st.title("📊 分析看板")
    st.info("可视化看板开发中——后续用 pyecharts 画图。")

elif page == "🎯 求职匹配":
    st.title("🎯 求职匹配")
    st.info("人岗匹配开发中——后续接入简历打分。")