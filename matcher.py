# -*- coding: utf-8 -*-
"""人岗匹配 v0：可解释规则 + 关键词打分，不依赖 LLM / 不联网。

数据源：jobsearchradar 招聘库 jobs.db（快照）。
字段映射（jobs.db 实测）：
  recruit_type: 'social'=社招 / 'campus'=校招 / 'intern'=实习
  degree_min:   '本科'/'大专'/'硕士'/'博士'/'本科及以上'/'不限'/None 等
  cities:       JSON 数组字符串，如 '["杭州"]'
  publish_at:   'YYYY-MM-DD'；closed_at IS NULL 表示在招

关键词匹配规则：
  - 含 ASCII 字母的关键词（如 AI/RAG/Python/SQL）用词边界匹配（大小写不敏感），避免 "AI" 命中 Trainee、"RAG" 命中 Storage、"SQL" 命中 NoSQL
  - 纯中文关键词用子串匹配，命中词做"最长匹配去重叠"（"数据"与"数据分析"同命中只计一次）
"""
import sqlite3, glob, os, json, re
from datetime import datetime
import pandas as pd

DB = sorted(glob.glob(os.path.expanduser("~/.cache/jobradar/snapshots/*/jobs.db")))[-1]

RECRUIT_TYPE_MAP = {"实习": "intern", "校招": "campus", "社招": "social"}
RECRUIT_TYPE_REV = {v: k for k, v in RECRUIT_TYPE_MAP.items()}

# 打分权重（常量；方向决定"对不对路"，技能决定"匹配度"，新鲜度决定"是否还在招"）
W_DIRECTION = 3.0
W_SKILL = 2.0
W_FRESH = 1.0

# 学历等级（候选人学历 >= 岗位最低要求 即通过）
DEGREE_LEVELS = {"博士": 4, "硕士": 3, "本科": 2, "大专": 1, "专科": 1, "中专": 1, "中技": 1}

NOW = datetime.now()  # 新鲜度基准：当前日期


def _parse_cities(s):
    if not s:
        return []
    try:
        arr = json.loads(s)
        return [x for x in arr if x]
    except Exception:
        return [str(s)]


def _single_degree(s):
    s = str(s).strip()
    if s in ("", "不限", "nan", "None"):
        return None
    for name, lvl in DEGREE_LEVELS.items():
        if name in s:
            return lvl
    return None


def _job_min_degree(d):
    """岗位 degree_min → 最低要求等级。'本科及以上'→2；'本科/硕士'→2(取最低)；'不限'/None→None。"""
    if d is None or (isinstance(d, float) and pd.isna(d)):
        return None
    s = str(d).strip()
    if s in ("", "不限"):
        return None
    parts = re.split(r"[/、,，或]", s)
    lvls = []
    for p in parts:
        lv = _single_degree(p)
        if lv is not None:
            lvls.append(lv)
    return min(lvls) if lvls else None


def _cand_degree(degrees):
    """候选人学历列表 → 最高等级；空/全'不限' → None（不限制学历）。"""
    if not degrees:
        return None
    lvls = []
    for d in degrees:
        lv = _single_degree(d)
        if lv is not None:
            lvls.append(lv)
    return max(lvls) if lvls else None


def _degree_ok(degree_min, degrees):
    if not degrees:
        return True
    cand = _cand_degree(degrees)
    if cand is None:  # 候选人"不限" → 不限制学历
        return True
    job_req = _job_min_degree(degree_min)
    if job_req is None:  # 岗位未注明/不限
        return True
    return cand >= job_req


def load_jobs():
    con = sqlite3.connect(DB)
    df = pd.read_sql_query("""
        SELECT j.id, j.source_job_id, j.title AS 岗位, c.name AS 公司, j.cities AS 城市_raw,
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
    df["发布时间_dt"] = pd.to_datetime(df["发布时间"], errors="coerce")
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
        m &= df["grad_year"].isin(gyears)
    since = profile.get("publish_since")
    if since:
        m &= df["发布时间_dt"] >= pd.to_datetime(since, errors="coerce")
    return df[m].copy()


def _raw_hits(text, keywords):
    """返回命中的关键词（ASCII 用词边界、中文用子串；不去重叠）。"""
    if not text or not keywords:
        return []
    t = str(text)
    hits = []
    for k in keywords:
        k = str(k).strip()
        if not k:
            continue
        if re.search(r"[a-zA-Z]", k):
            if re.search(r"(?<![a-zA-Z0-9])" + re.escape(k) + r"(?![a-zA-Z0-9])", t, re.IGNORECASE):
                hits.append(k)
        else:
            if k in t:
                hits.append(k)
    return hits


def _dedupe_overlap(hits):
    """最长匹配去重叠：若命中词 A 是命中词 B 的子串，去掉 A（避免"数据"+"数据分析"重复计分）。"""
    kept = []
    for h in sorted(set(hits), key=len, reverse=True):
        if not any(h in k2 for k2 in kept):
            kept.append(h)
    return kept


def score_jobs(df, profile):
    dk = profile.get("direction_keywords") or []
    sk = profile.get("skills") or []
    scores, tags_list = [], []
    for _, r in df.iterrows():
        dh = _dedupe_overlap(_raw_hits(r.get("岗位"), dk) + _raw_hits(r.get("类别"), dk))
        sh = _dedupe_overlap(_raw_hits(r.get("岗位"), sk) + _raw_hits(r.get("类别"), sk) + _raw_hits(r.get("部门"), sk))
        fresh = 0.0
        pd_ = r.get("发布时间_dt")
        if pd.notna(pd_):
            days = (NOW - pd_).days
            if days <= 30:
                fresh = 1.0
            elif days <= 90:
                fresh = 0.5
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


def validate_profile(profile):
    """校验画像；top_k 钳制为正整数（1..100）。返回 (ok, err)。"""
    if not isinstance(profile, dict):
        return False, "画像必须是 JSON 对象"
    for key in ("cities", "recruit_types", "degrees", "direction_keywords", "skills"):
        v = profile.get(key)
        if v is None:
            continue
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            return False, f"字段 {key} 应为字符串数组"
    try:
        k = int(profile.get("top_k", 20))
        profile["top_k"] = max(1, min(k, 100))
    except Exception:
        profile["top_k"] = 20
    return True, ""


def match(profile):
    ok, err = validate_profile(profile)
    if not ok:
        raise ValueError(err)
    df = load_jobs()
    df = filter_hard(df, profile)
    if df.empty:
        return df
    df = score_jobs(df, profile)
    df = df.sort_values(["score", "发布时间_dt", "id"], ascending=[False, False, True])
    k = int(profile.get("top_k", 20))
    return df.head(k).reset_index(drop=True)