# -*- coding: utf-8 -*-
"""skill_tags 回归用例：span 最长匹配、ASCII 词边界（含 _）、中文最长匹配。"""
import os
import skill_tags

HERE = os.path.dirname(os.path.abspath(__file__))
skills = skill_tags.load_skills(os.path.join(HERE, "data", "skills.json"))
alias_map = skill_tags.build_alias_map(skills)


def ids(text):
    return set(skill_tags.match_skill_ids(text, alias_map))


def main():
    cases = [
        ("向量数据库+独立数据库都命中", "熟悉向量数据库、Embedding、RAG，以及数据库、缓存", lambda r: "rag" in r and "sql" in r),
        ("Storage 不误命中 RAG", "Storage Storage", lambda r: "rag" not in r),
        ("NoSQL 不误命中 SQL", "NoSQL 数据库", lambda r: "sql" in r),
        ("大模型 API 调用命中 llm_api", "负责大模型 API 调用", lambda r: "llm_api" in r),
        ("数据清洗命中 data_clean（中文最长匹配）", "负责数据清洗与数据标注", lambda r: "data_clean" in r),
    ]
    ok = True
    for name, text, fn in cases:
        r = ids(text)
        passed = fn(r)
        ok = ok and passed
        print(("PASS" if passed else "FAIL"), name, "->", sorted(r))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())