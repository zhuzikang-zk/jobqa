# -*- coding: utf-8 -*-
"""skill_tags / matcher 回归用例。"""
import os
import skill_tags
import matcher

HERE = os.path.dirname(os.path.abspath(__file__))
skills = skill_tags.load_skills(os.path.join(HERE, "data", "skills.json"))
alias_map = skill_tags.build_alias_map(skills)
name_map = skill_tags.build_name_map(skills)


def spans(text):
    return skill_tags.match_spans(text, alias_map)


def ids(text):
    return {sp[2] for sp in spans(text)}


def main():
    results = []

    def check(name, cond, detail=""):
        results.append((name, cond, detail))
        print(("PASS" if cond else "FAIL"), name, detail)

    sp = spans("熟悉向量数据库")
    check("向量数据库单独只命中 rag", ids("熟悉向量数据库") == {"rag"} and {x[3] for x in sp} == {"向量数据库"})

    sp2 = spans("熟悉向量数据库，以及数据库")
    check("向量数据库+独立数据库都命中", {"rag", "sql"} <= ids("熟悉向量数据库，以及数据库") and {x[3] for x in sp2} >= {"向量数据库", "数据库"})

    check("Storage 不命中 RAG", ids("Storage Storage") == set())
    check("NoSQL 单独不命中 SQL", ids("NoSQL") == set())

    sp5 = spans("负责大模型 API 调用")
    aliases5 = {x[3] for x in sp5}
    check("大模型 API 边界（命中别名=大模型 API）", "大模型 API" in aliases5 and "大模型" not in aliases5 and "llm_api" in ids("负责大模型 API 调用"))

    sp6 = spans("负责数据清洗与数据标注")
    aliases6 = {x[3] for x in sp6}
    check("中文最长匹配（数据清洗+数据标注）", aliases6 == {"数据清洗", "数据标注"} and ids("负责数据清洗与数据标注") == {"data_clean"})

    check("Trainee/Email 不命中 AI（matcher 边界）", matcher._raw_hits("Trainee Email", ["AI"]) == [] and matcher._raw_hits("AI 应用", ["AI"]) == ["AI"])
    check("matcher 中文去重叠", matcher._dedupe_overlap(["数据", "数据分析"]) == ["数据分析"])

    ids9, gaps9 = skill_tags.map_candidate_skills(["SQL / 数据库", "RAG / 检索增强", "PyTorch"], alias_map, name_map)
    check("map_candidate_skills 支持 name", set(ids9) == {"sql", "rag"} and gaps9 == ["PyTorch"], f"ids={ids9} gaps={gaps9}")

    # --- 候选人子集不能绕过全词典最长匹配（假阳性回归） ---
    check("候选人仅 sql 时「向量数据库」不命中 sql",
          skill_tags.match_candidate_skill_ids("向量数据库", alias_map, {"sql"}) == [])
    check("候选人仅 git 时「GitHub Copilot」不命中 git",
          skill_tags.match_candidate_skill_ids("GitHub Copilot", alias_map, {"git"}) == [])
    check("候选人仅 backend 时「大模型 API 开发」不命中 backend",
          skill_tags.match_candidate_skill_ids("大模型 API 开发", alias_map, {"backend"}) == [])

    sub = skill_tags.build_alias_map_for_ids(skills, {"sql"})
    check("子集别名直接匹配会误判（证明需全词典匹配+交集）",
          {"SQL", "数据库"} <= set(sub) and skill_tags.match_skill_ids("向量数据库", sub) == ["sql"],
          str(skill_tags.match_skill_ids("向量数据库", sub)))

    ok = all(c for _, c, _ in results)
    print(f"\n{sum(1 for _, c, _ in results if c)}/{len(results)} PASS")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())