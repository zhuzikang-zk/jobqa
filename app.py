# -*- coding: utf-8 -*-
import sqlite3, glob, os, subprocess, json
import pandas as pd
import streamlit as st
import matcher

st.set_page_config(page_title="招聘数据智能问数系统", layout="wide")

DB = sorted(glob.glob(os.path.expanduser("~/.cache/jobradar/snapshots/*/jobs.db")))[-1]
JOBRADAR = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python312\Scripts\jobradar.exe")
CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

def load_config():
    try:
        with open(CONFIG, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_config(cfg):
    try:
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

cfg = load_config()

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
    def clean_cities(s):
        try:
            arr = json.loads(s or "[]")
            return "、".join(arr) if arr else "—"
        except Exception:
            return s or "—"
    df["城市"] = df["城市"].map(clean_cities)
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
    st.subheader("岗位样例（点击任意一行，右侧显示详情）")
    df = load_preview()
    table_pct = st.session_state.get("table_pct", cfg.get("table_pct", 60))
    left, right = st.columns([table_pct, 100 - table_pct])
    with left:
        event = st.dataframe(
            df,
            column_config={
                "链接": st.column_config.LinkColumn("投递链接", display_text="打开 →")
            },
            on_select="rerun",
            selection_mode="single-row",
            width="stretch",
            key="job_table"
        )
    with right:
        if event.selection.rows:
            idx = event.selection.rows[0]
            row = df.iloc[idx]
            with st.container(border=True):
                st.markdown(f"### {row['岗位']}")
                st.markdown(f"**公司**：{row['公司']}")
                st.markdown(f"**城市**：{row['城市']}　　**类型**：{row['类型'] or '—'}　　**学历**：{row['学历'] or '—'}")
                st.markdown(f"**部门**：{row['部门'] or '—'}　　**发布时间**：{row['发布时间'] or '—'}")
                if row['链接']:
                    st.link_button("去投递 →", row['链接'])
        else:
            st.info("👈 点击左侧表格任意一行，这里显示岗位详情")

    st.slider("表格宽度占比（%）", 40, 85, table_pct, key="table_pct")
    if st.session_state["table_pct"] != cfg.get("table_pct"):
        cfg["table_pct"] = st.session_state["table_pct"]
        save_config(cfg)
    st.caption("拖动调整表格与详情卡的宽度比例，自动保存")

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
    st.caption("人岗匹配 v0：硬条件筛选 + 关键词打分（不依赖 LLM、不联网）")
    examples_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")
    profile_files = sorted(glob.glob(os.path.join(examples_dir, "profile_*.json")))

    mode = st.radio("画像来源", ["用内置示例画像", "手动填写画像"], horizontal=True)

    profile = None
    if mode == "用内置示例画像":
        if profile_files:
            names = []
            for p in profile_files:
                with open(p, encoding="utf-8") as f:
                    names.append(json.load(f).get("name", os.path.basename(p)))
            sel = st.selectbox("示例画像", names)
            with open(profile_files[names.index(sel)], encoding="utf-8") as f:
                profile = json.load(f)
        else:
            st.warning("未找到示例画像文件")
    else:
        cities = st.text_input("城市（逗号分隔，留空=不限）", "杭州")
        rtypes = st.multiselect("类型", ["实习", "校招", "社招"])
        degrees = st.multiselect("学历", ["不限", "大专", "本科", "硕士", "博士"])
        dkw = st.text_input("方向关键词（逗号分隔）", "AI,大模型,Agent")
        skills = st.text_input("技能（逗号分隔）", "Python,SQL")
        topk = st.slider("Top-K", 5, 50, 20)
        profile = {
            "name": "手动画像",
            "cities": [x.strip() for x in cities.split(",") if x.strip()],
            "recruit_types": rtypes,
            "degrees": degrees,
            "grad_years": [],
            "direction_keywords": [x.strip() for x in dkw.split(",") if x.strip()],
            "skills": [x.strip() for x in skills.split(",") if x.strip()],
            "publish_since": "",
            "top_k": topk,
        }

    skill_w = st.slider("技能标签分权重（0=关闭）", 0.0, 2.0, 0.0, 0.5)
    if profile:
        _gaps = matcher.candidate_skill_gaps(profile)
        if _gaps:
            st.warning("以下候选技能在词典中未覆盖（匹配时会被忽略）：" + "、".join(_gaps))
    if st.button("开始匹配") and profile:
        with st.spinner("匹配中…"):
            try:
                result = matcher.match(profile, skill_tag_weight=skill_w)
            except Exception as e:
                st.error(f"匹配出错：{e}")
                result = None
        if result is not None and not result.empty:
            st.success(f"返回 Top-{len(result)} 条")
            show = result[["公司", "岗位", "城市", "类型", "学历", "发布时间", "score", "tags", "链接"]].rename(columns={"tags": "命中理由"})
            st.dataframe(
                show,
                column_config={"链接": st.column_config.LinkColumn("投递链接", display_text="打开 →")},
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("无匹配结果，试试放宽条件")