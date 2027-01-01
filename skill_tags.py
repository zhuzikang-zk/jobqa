# -*- coding: utf-8 -*-
"""技能词典加载与匹配（公开词典版）。

来源：data/skills.json（复制自 jd_kb/skills_public.json，2027-01-02，只含公开字段 id/name/category/aliases）。
匹配规则与 _tools/jd_kb.py 对齐：
  - ASCII 别名词边界（含 [A-Za-z0-9_]），大小写不敏感
  - 中文/混合别名子串 + 首尾 ASCII 边界
  - 基于位置的 span 最长匹配：同一文本位置只留最长命中，其它位置独立计数
"""
import json, re


def load_skills(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_alias_map(skills):
    m = {}
    for s in skills:
        for a in s.get("aliases", []):
            a = str(a).strip()
            if a:
                m[a] = s["id"]
    return m


def build_name_map(skills):
    return {s["id"]: s.get("name", s["id"]) for s in skills}


def _find_spans(text, alias):
    if not text or not alias:
        return []
    esc = re.escape(alias)
    a0, a1 = alias[0], alias[-1]
    pre = r"(?<![A-Za-z0-9_])" if (a0.isascii() and (a0.isalnum() or a0 == "_")) else ""
    post = r"(?![A-Za-z0-9_])" if (a1.isascii() and (a1.isalnum() or a1 == "_")) else ""
    pat = pre + esc + post
    return [(m.start(), m.end()) for m in re.finditer(pat, text, re.IGNORECASE)]


def match_spans(text, alias_map):
    """基于位置的最长匹配：返回 [(start, end, skill_id, alias)]，按位置排序。"""
    raw = []
    for alias, sid in alias_map.items():
        for s, e in _find_spans(text, alias):
            raw.append((s, e, sid, alias))
    raw.sort(key=lambda x: (-(x[1] - x[0]), x[0], x[2]))
    taken = []
    picked = []
    for s, e, sid, alias in raw:
        if any(not (e <= ts or s >= te) for ts, te in taken):
            continue
        taken.append((s, e))
        picked.append((s, e, sid, alias))
    picked.sort(key=lambda x: x[0])
    return picked


def match_skill_ids(text, alias_map):
    ids = []
    for _s, _e, sid, _alias in match_spans(text, alias_map):
        if sid not in ids:
            ids.append(sid)
    return ids


def map_candidate_skills(candidate_skills, alias_map):
    """把候选人技能串映射到词典技能 id；返回 (ids, 未命中的缺口列表)。"""
    lower = {a.lower(): sid for a, sid in alias_map.items()}
    ids, gaps = [], []
    for c in candidate_skills:
        c = str(c).strip()
        if not c:
            continue
        sid = alias_map.get(c) or lower.get(c.lower())
        if sid:
            if sid not in ids:
                ids.append(sid)
        else:
            gaps.append(c)
    return ids, gaps