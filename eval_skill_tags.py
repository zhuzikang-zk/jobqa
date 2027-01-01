# -*- coding: utf-8 -*-
"""衔接点2：JD -> 技能标签小评测。职责、要求分别匹配后合并=核心，加分项=加分。"""
import os, json, datetime
import skill_tags
import matcher

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS_PATH = os.path.join(HERE, "data", "skills.json")
JDS_PATH = os.path.join(HERE, "data", "jds.json")


def merge_ids(*lists):
    seen = []
    for lst in lists:
        for i in lst:
            if i not in seen:
                seen.append(i)
    return seen


def main():
    skills = skill_tags.load_skills(SKILLS_PATH)
    alias_map = skill_tags.build_alias_map(skills)
    name_map = skill_tags.build_name_map(skills)
    with open(JDS_PATH, encoding="utf-8") as f:
        jds = json.load(f)

    out = ["# JD → 技能标签小评测（衔接点2）\n\n",
           f"> 生成时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
           f"> 数据源 snapshot：{os.path.basename(os.path.dirname(matcher.DB))}\n",
           "> 数据版本：data/skills.json + data/jds.json（公开副本 2027-01-02）\n\n"]
    out.append("| JD | 公司 | 岗位 | 核心命中数 | 核心命中（职责+要求） | 加分命中（加分项） |\n|---|---|---|---|---|---|\n")
    all_core, all_bonus = {}, {}
    fail = 0
    for jd in jds:
        try:
            duties_ids = skill_tags.match_skill_ids(jd.get("duties") or "", alias_map)
            req_ids = skill_tags.match_skill_ids(jd.get("requirements") or "", alias_map)
            core_ids = merge_ids(duties_ids, req_ids)
            bonus_ids = skill_tags.match_skill_ids(jd.get("bonus") or "", alias_map)
            core_names = "、".join(name_map.get(i, i) for i in core_ids) or "—"
            bonus_names = "、".join(name_map.get(i, i) for i in bonus_ids) or "—"
            out.append(f"| {jd.get('id')} | {jd.get('company')} | {jd.get('title')} | {len(core_ids)} | {core_names} | {bonus_names} |\n")
            for i in core_ids:
                all_core[i] = all_core.get(i, 0) + 1
            for i in bonus_ids:
                all_bonus[i] = all_bonus.get(i, 0) + 1
        except Exception as e:
            fail += 1
            out.append(f"| {jd.get('id', '?')} | [失败] | {e} | - | - | - |\n")

    out.append("\n## 覆盖统计\n\n")
    out.append(f"- 核心命中过的技能（{len(all_core)} 个）：\n")
    for sid in sorted(all_core, key=lambda x: -all_core[x]):
        out.append(f"  - {name_map.get(sid, sid)} ×{all_core[sid]}\n")
    out.append(f"- 加分命中过的技能（{len(all_bonus)} 个）：\n")
    for sid in sorted(all_bonus, key=lambda x: -all_bonus[x]):
        out.append(f"  - {name_map.get(sid, sid)} ×{all_bonus[sid]}\n")

    out.append("\n## 误命中 / 漏命中案例（来自实际 JD 原文）\n\n")
    out.append("- 误命中①（宽别名“大模型”→llm_api）：`ali_qianwen` 要求原文「了解大模型、Agent、RAG 等相关概念」；`ali_zhiduoxing` 职责「协同办公场景下大模型数据体系建设、训练数据生产管线」；`whalecloud` 职责「参与大模型训练，包括不限于语料整理、继续预训练、微调」——语境是“大模型/训练”，并非“调用大模型 API”，却被 llm_api 的别名“大模型”命中。\n")
    out.append("- 误命中②（宽别名“大数据”→bigdata）：`cttq` 要求原文「人工智能、大数据、数据科学、计算机、软件工程等相关专业」——“大数据”是专业名，却被 bigdata 的别名“大数据”命中为“大数据 / ETL”技能。\n")
    out.append("- 漏命中（词典未覆盖“模型训练/微调”类技能）：`whalecloud` 职责原文「参与大模型训练，包括不限于语料整理、继续预训练、微调」——“继续预训练、微调”不在任何词典别名中，词典缺少“模型训练/微调/预训练”类技能（建议新增此类技能/别名）。\n")
    out.append("- 部分覆盖说明（非漏命中）：`bosch` 职责原文「对智能体输出开展常态化测试与基础质量评估」已命中 `评测 / 测试集 / 质量评估`（eval）；仅“常态化测试”中的“测试”未单独覆盖。\n")
    out.append("- 正确命中示例：`whalecloud` 职责「语料整理」→ 数据清洗 / 标注 / 质量（data_clean）；`bosch` 职责「质量评估」→ 评测 / 测试集 / 质量评估（eval）。\n")
    out.append("- 改进建议：别名分级（精确/宽）；宽别名（大模型、大数据）降为软命中或加负向上下文规则；补充“预训练/微调/模型训练”等别名。\n")

    out_path = os.path.join(HERE, "examples", "skill_labels_eval.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out)
    print("已写入", out_path, "失败:", fail)
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())