# -*- coding: utf-8 -*-
"""人岗匹配 v0 评测：读画像 + 招聘库，输出 Top-K + 消融对比(A/B)。"""

import sys, os, json, glob
import pandas as pd
import matcher

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, "examples")


def eval_profile(profile_path, out_lines):
    with open(profile_path, encoding="utf-8") as f:
        profile = json.load(f)
    out_lines.append(f"\n## {profile['name']}\n\n")
    out_lines.append(
        f"- 条件：城市={profile.get('cities')} 类型={profile.get('recruit_types')} "
        f"学历={profile.get('degrees')} 方向词={profile.get('direction_keywords')} "
        f"技能={profile.get('skills')}\n"
    )
    df = matcher.load_jobs()
    filtered = matcher.filter_hard(df, profile)
    k = int(profile.get("top_k", 20))
    out_lines.append(f"- 硬条件命中数（在招且满足城市/类型/学历/时间）：**{len(filtered)}**\n")

    if filtered.empty:
        out_lines.append("- 无匹配结果\n")
        return

    a = filtered.sort_values("发布时间", ascending=False).head(k)
    b = matcher.score_jobs(filtered, profile).sort_values(["score", "发布时间"], ascending=[False, False]).head(k)

    out_lines.append("\n### 消融 B（打分排序）Top-10\n\n")
    out_lines.append("| # | 公司 | 岗位 | 城市 | 类型 | 学历 | score | 命中理由 |\n|---|---|---|---|---|---|---|---|\n")
    for i, (_, r) in enumerate(b.head(10).iterrows(), 1):
        out_lines.append(f"| {i} | {r['公司']} | {r['岗位']} | {r['城市']} | {r['类型']} | {r['学历']} | {r['score']} | {r['tags'] or '—'} |\n")

    out_lines.append("\n### 消融 A（只看时间）Top-10 概览\n\n")
    out_lines.append("| # | 公司 | 岗位 | 城市 | 发布时间 |\n|---|---|---|---|---|\n")
    for i, (_, r) in enumerate(a.head(10).iterrows(), 1):
        out_lines.append(f"| {i} | {r['公司']} | {r['岗位']} | {r['城市']} | {r['发布时间']} |\n")

    a_ids = set(a.head(5)["id"])
    b_ids = set(b.head(10)["id"])
    overlap = len(a_ids & b_ids)
    out_lines.append(f"\n- 消融对比：A(按时间)Top5 与 B(按分)Top10 重合 **{overlap}** 条（重合少=关键词打分确实在改变排序，而非只看时间）。\n")


def main():
    paths = sys.argv[1:] if len(sys.argv) > 1 else sorted(glob.glob(os.path.join(EXAMPLES, "*.json")))
    out = ["# 人岗匹配 v0 评测结果\n\n", f"> 生成时间：{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}\n", f"> 数据源：{matcher.DB}\n"]
    for p in paths:
        try:
            eval_profile(p, out)
        except Exception as e:
            out.append(f"\n## [跳过] {os.path.basename(p)}：{e}\n")
    out_path = os.path.join(EXAMPLES, "match_eval_example.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out)
    print("已写入", out_path)


if __name__ == "__main__":
    main()