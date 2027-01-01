# -*- coding: utf-8 -*-
"""人岗匹配 v0：可解释规则 + 关键词打分，不依赖 LLM / 不联网。

数据源：jobsearchradar 招聘库 jobs.db（快照）。
字段实测映射（2027-01-01 查库）：
  recruit_type: 'social'=社招(26.4万) / 'campus'=校招(9.4万) / 'intern'=实习(3.0万)
  degree_min:   '本科'(17.3万) / None(未注明) / '大专' / '硕士' / '博士' / '本科及以上' / '不限' 等
  cities:       JSON 数组字符串，如 '["杭州"]'
  publish_at:   'YYYY-MM-DD'
  closed_at IS NULL: 在招（与数据预览口径一致，当前约 30.1 万）
"""
import sqlite3, glob, os, json
from datetime import datetime
import pandas as pd

DB = sorted(glob.glob(os.path.expanduser("~/.cache/jobradar/snapshots/*/jobs.db")))[-1]

RECRUIT_TYPE_MAP = {"实习": "intern", "校招": "campus", "社招": "social"}
RECRUIT_TYPE_REV = {v: k for k, v in RECRUIT_TYPE_MAP.items()}

# 打分权重（常量；理由：方向决定"对不对路"，技能决定"匹配度"，新鲜度决定"是否还在招"）
W_DIRECTION = 3.0
W_SKILL = 2.0
W_FRESH = 1.0

# 学历等级（用于"候选人学历 >= 岗位要求"，兼容"本科及以上/硕士研究生"等写法）
DEGREE_ORDER = [("博士", 4), ("硕士", 3), ("本科", 2), ("大专", 1), ("专科", 1), ("中专", 1), ("中技", 1)]


def _parse_cities(s):
    if not s:
        return []
    try:
        arr = json.loads(s)
        return [x for x in arr if x]
    except Exception:
        return [str(s)]


def _base_degree(d):
    if not d or str(d).strip() == "不限":
        return 0
    s = str(d)
    for name, lvl in DEGREE_ORDER:
        if name in s:
            return lvl
    return 0


def _degree_ok(degree_min, degrees):
    if not degrees:
        return True
    if not degree_min or str(degree_min).strip() == "不限":
        return True
    job_req = _base_degree(degree_min)
    cand = max(_base_degree(d) for d in degrees)
    return cand >= job_req


def load_jobs():
    con = sqlite3.connect(DB)
    df = pd.read_sql_query("""
        SELECT j.id, j.title AS 岗位, c.name AS 公司, j.cities AS 城市_raw,
               j.recruit_type AS 类型_raw, j.degree_min AS 学历_raw,
               j.category AS 类别, j.department AS 部门,
               j.grad_year, j.publish_at AS 发布时间, j.url AS 链接
        FROM job j LEFT JOIN company c ON j.company_id = c.id
        WHERE j.closed_at IS NULL
    """, con)
    con.close()
    df["城市_list"] = df["城市_raw"].map(_parse_cities)
    df["城市"] = df["城市_list"].map(lambda x: "、".join(x) if x else "—")
    df["类型"] = df["类型_raw"].map(lambda x: RECRUIT_TYPE_REV.get(x, x or "—"))
    df["学历"] = df["学历_raw"].map(lambda x: (x if (pd.notna(x) and str(x).strip() not in ("", "nan")) else "不限"))
    return df


def filter_hard(df, profile):
    m = pd.Series(True, index=df.index)
    cities = profile.get("cities") or []
    if cities:
        m &= df["城市_list"].map(lambda cl: bool(set(cl) & set(cities)))
    rtypes = profile.get("recruit_types") or []
    if rtypes:
        want = [RECRUIT_TYPE_MAP.get(t, t) for t in rtypes]
        m &= df["类型_raw"].isin(want)
    m &= df["学历_raw"].map(lambda d: _degree_ok(d, profile.get("degrees") or []))
    gyears = profile.get("grad_years") or []
    if gyears:
        m &= df["grad_year"].isin(gyears)  # grad_year 覆盖率仅约 9%，一般留空
    since = profile.get("publish_since")
    if since:
        m &= df["发布时间"] >= since
    return df[m].copy()


def _hits(text, keywords):
    if not text or not keywords:
        return []
    t = str(text).lower()
    return [k for k in keywords if k and str(k).lower() in t]


def _freshness(date_str, ref):
    try:
        d = datetime.strptime(str(date_str), "%Y-%m-%d")
        days = (ref - d).days
        if days <= 30:
            return 1.0
        if days <= 90:
            return 0.5
    except Exception:
        pass
    return 0.0


def score_jobs(df, profile):
    dk = profile.get("direction_keywords") or []
    sk = profile.get("skills") or []
    ref = pd.to_datetime(df["发布时间"], errors="coerce").max()
    scores, tags_list = [], []
    for _, r in df.iterrows():
        dh = _hits(r.get("岗位"), dk) + _hits(r.get("类别"), dk)
        dh = list(dict.fromkeys(dh))
        sh = _hits(r.get("岗位"), sk) + _hits(r.get("类别"), sk) + _hits(r.get("部门"), sk)
        sh = list(dict.fromkeys(sh))
        fresh = _freshness(r.get("发布时间"), ref)
        score = W_DIRECTION * len(dh) + W_SKILL * len(sh) + W_FRESH * fresh
        tags = []
        if dh:
            tags.append("方向:" + "、".join(dh))
        if sh:
            tags.append("技能:" + "、".join(sh))
        scores.append(round(score, 1))
        tags_list.append("；".join(tags))
    df = df.copy()
    df["score"] = scores
    df["tags"] = tags_list
    return df


def match(profile):
    df = load_jobs()
    df = filter_hard(df, profile)
    if df.empty:
        return df
    df = score_jobs(df, profile)
    df = df.sort_values(["score", "发布时间"], ascending=[False, False])
    k = int(profile.get("top_k", 20))
    return df.head(k).reset_index(drop=True)