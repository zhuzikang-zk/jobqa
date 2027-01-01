# -*- coding: utf-8 -*-
"""技能词典加载与匹配（公开词典版）。

来源：data/skills.json（复制自 jd_kb/skills_public.json，2027-01-02，只含公开字段 id/name/category/aliases）。
匹配规则与 _tools/jd_kb.py 对齐：ASCII 词边界（含 _）、中文/混合子串+首尾边界、基于位置的 span 最长匹配。
别名正则预编译缓存。
"""
import json, re

_ALIAS_PAT = {}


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


def build_alias_map_for_ids(skills, ids):
    """仅返回指定技能 id 的别名映射（注意：仅作工具/测试用，不能替代全词典最长匹配）。"""
    ids = set(ids)
    m = {}
    for s in skills:
        if s.get("id") in ids:
            for a in s.get("aliases", []):
                a = str(a).strip()
                if a:
                    m[a] = s["id"]
    return m


def _alias_pattern(alias):
    pat = _ALIAS_PAT.get(alias)
    if pat is not None:
        return pat
    esc = re.escape(alias)
    a0, a1 = alias[0], alias[-1]
    pre = r"(?<![A-Za-z0-9_])" if (a0.isascii() and (a0.isalnum() or a0 == "_")) else ""
    post = r"(?![A-Za-z0-9_])" if (a1.isascii() and (a1.isalnum() or a1 == "_")) else ""
    pat = re.compile(pre + esc + post, re.IGNORECASE)
    _ALIAS_PAT[alias] = pat
    return pat


def _find_spans(text, alias):
    if not text or not alias:
        return []
    return [(m.start(), m.end()) for m in _alias_pattern(alias).finditer(text)]


def match_spans(text, alias_map):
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


def match_candidate_skill_ids(text, alias_map, cand_ids):
    """先用全词典做 span 最长匹配，再与候选人技能 id 取交集（避免子集匹配的假阳性）。"""
    ids = match_skill_ids(text, alias_map)
    cand = set(cand_ids)
    return [i for i in ids if i in cand]


def map_candidate_skills(candidate_skills, alias_map, name_map=None):
    """把候选人技能串映射到词典技能 id；支持别名/词典 name（含按 / 拆分的部分）。返回 (ids, 缺口)。"""
    lower = {a.lower(): sid for a, sid in alias_map.items()}
    nm_lookup = {}
    if name_map:
        for sid, nm in name_map.items():
            n = str(nm).strip()
            if not n:
                continue
            nm_lookup[n.lower()] = sid
            for part in re.split(r"[/／]", n):
                p = part.strip().lower()
                if p and p not in nm_lookup:
                    nm_lookup[p] = sid
    ids, gaps = [], []
    for c in candidate_skills:
        c = str(c).strip()
        if not c:
            continue
        sid = alias_map.get(c) or lower.get(c.lower()) or nm_lookup.get(c.lower())
        if not sid:
            for part in re.split(r"[/／]", c):
                p = part.strip().lower()
                if p and (lower.get(p) or nm_lookup.get(p)):
                    sid = lower.get(p) or nm_lookup.get(p)
                    break
        if sid:
            if sid not in ids:
                ids.append(sid)
        else:
            gaps.append(c)
    return ids, gaps