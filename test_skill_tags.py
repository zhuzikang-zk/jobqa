# -*- coding: utf-8 -*-
"""skill_tags / matcher 回归用例：span 最长匹配、ASCII 词边界（含 _）、中文最长匹配、name 映射。"""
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

    # 1. 向量数据库内部“数据库”不重复计分：单独文本只命中 rag
    sp = spans("熟悉向量数据库")
    check("向量数据库单独只命中 rag", ids("熟悉向量数据库") == {"rag"} and {x[3] for x in sp} == {"向量数据库"}, sorted(ids("熟悉向量数据库")))

    # 2. 向量数据库 + 独立数据库都要命中
    sp2 = spans("熟悉向量数据库，以及数据库")
    check("向量数据库+独立数据库都命中", {"rag", "sql"} <= ids("熟悉向量数据库，以及数据库") and {x[3] for x in sp2} >= {"向量数据库", "数据库"}, sorted(ids("熟悉向量数据库，以及数据库")))

    # 3. ASCII 边界：Storage 不命中 RAG
    check("Storage 不命中 RAG", ids("Storage Storage") == set(), sorted(ids("Storage Storage")))

    # 4. NoSQL 单独不命中 SQL
    check("NoSQL 单独不命中 SQL", ids("NoSQL") == set(), sorted(ids("NoSQL")))

    # 5. 大模型 API 边界：命中别名“大模型 API”而非被“大模型”兜底
    sp5 = spans("负责大模型 API 调用")
    aliases5 = {x[3] for x in sp5}
    check("大模型 API 边界（命中别名=大模型 API）", "大模型 API" in aliases5 and "大模型" not in aliases5 and "llm_api" in ids("负责大模型 API 调用"), sorted(aliases5))

    # 6. 中文最长匹配：数据清洗/数据标注，不重复命中 清洗/标注
    sp6 = spans("负责数据清洗与数据标注")
    aliases6 = {x[3] for x in sp6}
    check("中文最长匹配（数据清洗+数据标注）", aliases6 == {"数据清洗", "数据标注"} and ids("负责数据清洗与数据标注") == {"data_clean"}, sorted(aliases6))

    # 7. Trainee/Email 不命中 AI（词典无 AI，测 matcher 方向关键词边界）
    check("Trainee/Email 不命中 AI（matcher 边界）", matcher._raw_hits("Trainee Email", ["AI"]) == [] and matcher._raw_hits("AI 应用", ["AI"]) == ["AI"], "")

    # 8. matcher 侧去重叠
    check("matcher 中文去重叠", matcher._dedupe_overlap(["数据", "数据分析"]) == ["数据分析"], str(matcher._dedupe_overlap(["数据", "数据分析"])))

    # 9. map_candidate_skills 支持词典 name
    ids9, gaps9 = skill_tags.map_candidate_skills(["SQL / 数据库", "RAG / 检索增强", "PyTorch"], alias_map, name_map)
    check("map_candidate_skills 支持 name", set(ids9) == {"sql", "rag"} and gaps9 == ["PyTorch"], f"ids={ids9} gaps={gaps9}")

    ok = all(c for _, c, _ in results)
    print(f"\n{sum(1 for _, c, _ in results if c)}/{len(results)} PASS")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())