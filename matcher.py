# -*- coding: utf-8 -*-
"""人岗匹配 v0：可解释规则 + 关键词打分，不依赖 LLM / 不联网。

数据源：jobsearchradar 招聘库 jobs.db（快照）。
技能标签分（衔接点，默认关闭）：只对"岗位技能标签 ∩ 候选人技能"计分，见 score_jobs。
"""
import sqlite3, glob, os, json, re
from datetime import datetime
import pandas as pd
import skill_tags

DB = sorted(glob.glob(os.path.expanduser("~/.cache/jobradar/snapshots/*/jobs.db")))[-1]

RECRUIT_TYPE_MAP = {"实习": "intern", "校招": "campus", "社招": "social"}
RECRUIT_TYPE_REV = {v: k for k, v in RECRUIT_TYPE_MAP.items()}

W_DIRECTION = 3.0
W_SKILL = 2.0
W_FRESH = 1.0

W_SKILL_TAG_TITLE = 2.0
W_SKILL_TAG_OTHER = 1.0

DEGREE_LEVELS = {"博士": 4, "硕士": 3, "本科": 2, "大专": 1, "专科": 1, "中专": 1, "中技": 1}

NOW = datetime.now()

_SKILLS = None
_SKILL_ALIAS = None
_SKILL_NAME = {}


def _load_skills():
    global _SKILLS, _SKILL_ALIAS, _SKILL_NAME
    if _SKILLS is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "skills.json")
        _SKILLS = skill_tags.load_skills(path)
        _SKILL_ALIAS = skill_tags.build_alias_map(_SKILLS)
        _SKILL_NAME = skill_tags.build_name_map(_SKILLS)
    return _SKILL_ALIAS, _SKILL_NAME, _SKILLS


def candidate_skill_gaps(profile):
    """候选人技能里词典未覆盖的（如 PyTorch/TensorFlow），返回缺口列表。"""
    amap, sname, _skills = _load_skills()
    _, gaps = skill_tags.map_candidate_skills(profile.get("skills") or [], amap, sname)
    return gaps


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
    if cand is None:
        return True
    job_req = _job_min_degree(degree_min)
    if job_req is None:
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
    if not text or not keywords:
        return []
    t = str(text)
    hits = []
    for k in keywords:
        k = str(k).strip()
        if not k:
            continue
        if re.search(r"[a-zA-Z]", k):
            if re.search(r"(?<![a-zA-Z0-9_])" + re.escape(k) + r"(?![a-zA-Z0-9_])", t, re.IGNORECASE):
                hits.append(k)
        else:
            if k in t:
                hits.append(k)
    return hits


def _dedupe_overlap(hits):
    kept = []
    for h in sorted(set(hits), key=len, reverse=True):
        if not any(h in k2 for k2 in kept):
            kept.append(h)
    return kept


def score_jobs(df, profile, skill_tag_weight=0.0):
    dk = profile.get("direction_keywords") or []
    sk = profile.get("skills") or []
    cand_ids = set()
    cand_alias = None
    sname = {}
    if skill_tag_weight > 0:
        amap, sname, skills_list = _load_skills()
        cand_ids, _ = skill_tags.map_candidate_skills(sk, amap, sname)
        cand_ids = set(cand_ids)
        cand_alias = skill_tags.build_alias_map_for_ids(skills_list, cand_ids) if cand_ids else {}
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
        st_score = 0.0
        st_names = []
        if cand_alias:
            t_ids = set(skill_tags.match_skill_ids(r.get("岗位"), cand_alias))
            c_ids = set(skill_tags.match_skill_ids(str(r.get("类别") or ""), cand_alias))
            d_ids = set(skill_tags.match_skill_ids(str(r.get("部门") or ""), cand_alias))
            inter = (t_ids | c_ids | d_ids) & cand_ids
            for sid in inter:
                st_score += W_SKILL_TAG_TITLE if sid in t_ids else W_SKILL_TAG_OTHER
            st_score *= skill_tag_weight
            st_names = [sname.get(sid, sid) for sid in sorted(inter)]
        score = W_DIRECTION * len(dh) + W_SKILL * len(sh) + W_FRESH * fresh + st_score
        tags = []
        if dh:
            tags.append("方向:" + "、".join(dh))
        if sh:
            tags.append("技能:" + "、".join(sh))
        if st_names:
            tags.append("技能标签:" + "、".join(st_names))
        scores.append(round(score, 1))
        tags_list.append("；".join(tags))
    df = df.copy()
    df["score"] = scores
    df["tags"] = tags_list
    return df


def validate_profile(profile):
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


def match(profile, skill_tag_weight=0.0):
    ok, err = validate_profile(profile)
    if not ok:
        raise ValueError(err)
    df = load_jobs()
    df = filter_hard(df, profile)
    if df.empty:
        return df
    df = score_jobs(df, profile, skill_tag_weight=skill_tag_weight)
    df = df.sort_values(["score", "发布时间_dt", "id"], ascending=[False, False, True])
    k = int(profile.get("top_k", 20))
    return df.head(k).reset_index(drop=True)