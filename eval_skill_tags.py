# -*- coding: utf-8 -*-
"""衔接点2：JD -> 技能标签小评测。职责+要求=核心，加分项=加分。"""
import os, json, datetime
import skill_tags

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS_PATH = os.path.join(HERE, "data", "skills.json")
JDS_PATH = os.path.join(HERE, "data", "jds.json")


def main():
    skills = skill_tags.load_skills(SKILLS_PATH)
    alias_map = skill_tags.build_alias_map(skills)
    name_map = skill_tags.build_name_map(skills)
    with open(JDS_PATH, encoding="utf-8") as f:
        jds = json.load(f)

    out = ["# JD → 技能标签小评测（衔接点2）\n\n",
           f"> 生成时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
           f"> 数据版本：data/skills.json + data/jds.json（公开副本 2027-01-02）\n\n"]
    out.append("| JD | 公司 | 岗位 | 核心命中数 | 核心命中（职责+要求） | 加分命中（加分项） |\n|---|---|---|---|---|---|\n")
    all_core, all_bonus = {}, {}
    for jd in jds:
        core_text = (jd.get("duties") or "") + " " + (jd.get("requirements") or "")
        core_ids = skill_tags.match_skill_ids(core_text, alias_map)
        bonus_ids = skill_tags.match_skill_ids(jd.get("bonus") or "", alias_map)
        core_names = "、".join(name_map.get(i, i) for i in core_ids) or "—"
        bonus_names = "、".join(name_map.get(i, i) for i in bonus_ids) or "—"
        out.append(f"| {jd.get('id')} | {jd.get('company')} | {jd.get('title')} | {len(core_ids)} | {core_names} | {bonus_names} |\n")
        for i in core_ids:
            all_core[i] = all_core.get(i, 0) + 1
        for i in bonus_ids:
            all_bonus[i] = all_bonus.get(i, 0) + 1

    out.append("\n## 覆盖统计\n\n")
    out.append(f"- 核心命中过的技能（{len(all_core)} 个）：\n")
    for sid in sorted(all_core, key=lambda x: -all_core[x]):
        out.append(f"  - {name_map.get(sid, sid)} ×{all_core[sid]}\n")
    out.append(f"- 加分命中过的技能（{len(all_bonus)} 个）：\n")
    for sid in sorted(all_bonus, key=lambda x: -all_bonus[x]):
        out.append(f"  - {name_map.get(sid, sid)} ×{all_bonus[sid]}\n")

    out.append("\n## 误命中 / 漏命中案例（具体）\n\n")
    out.append("- 误命中（宽别名）：llm_api 别名含“大模型”，会把“大模型算法工程师/大模型训练”岗位标成“大模型 API 调用”（实为模型研发，非调 API）。\n")
    out.append("- 误命中（短别名）：bigdata 别名“大数据”会命中“大数据/ETL”精确词，也会命中“大数据平台”等广义岗；ML/DL/BI/Web 等短别名对含下划线词需边界兜底。\n")
    out.append("- 漏命中：词典未覆盖“特征工程/模型微调/RLHF”等高频词，对应技能标签会漏。\n")
    out.append("- 改进：别名分级（精确/宽）；宽别名（大模型、数据）降为软命中，不与精确别名同权重。\n")

    out_path = os.path.join(HERE, "examples", "skill_labels_eval.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out)
    print("已写入", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())