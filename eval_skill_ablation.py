# -*- coding: utf-8 -*-
"""衔接点1 消融：B（关键词打分）vs B+技能标签分（交集），多权重敏感性。"""
import os, json, glob, datetime
import matcher

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, "examples")


def ranked(filtered, profile, w):
    df = matcher.score_jobs(filtered, profile, w)
    df = df.sort_values(["score", "发布时间_dt", "id"], ascending=[False, False, True])
    return df.head(int(profile.get("top_k", 20)))


def main():
    paths = sorted(glob.glob(os.path.join(EXAMPLES, "profile_*.json")))
    out = ["# 技能标签分消融（衔接点1）\n\n",
           f"> 生成时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
           f"> 数据源 snapshot：{os.path.basename(os.path.dirname(matcher.DB))}\n",
           "> 说明：本地正例召回未由本仓库评估（shortlist.csv 禁止读），**不能判定增益**，仅报告 Top-K 变化。\n\n"]
    ok_cnt = fail_cnt = 0
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                profile = json.load(f)
            k = int(profile.get("top_k", 20))
            df = matcher.load_jobs()
            filtered = matcher.filter_hard(df, profile)
            b = ranked(filtered, profile, 0.0)
            b_keys = set(b["id"])
            out.append(f"## {profile['name']}\n\n")
            gaps = matcher.candidate_skill_gaps(profile)
            if gaps:
                out.append(f"- 候选人技能词典覆盖缺口：{gaps}\n")
            out.append(f"\n| weight | Top-{k} 与 B 重合 | 新增 / 掉出 |\n|---|---|---|\n")
            for w in (0.5, 1.0, 2.0):
                bs = ranked(filtered, profile, w)
                bs_keys = set(bs["id"])
                overlap = len(b_keys & bs_keys)
                new = len(bs_keys - b_keys)
                dropped = len(b_keys - bs_keys)
                out.append(f"| {w} | {overlap} | 新增 {new} / 掉出 {dropped} |\n")
            bs1 = ranked(filtered, profile, 1.0)
            out.append("\n- weight=1.0 时 Top-5：\n")
            for i, (_, r) in enumerate(bs1.head(5).iterrows(), 1):
                out.append(f"  {i}. {r['公司']} | {r['岗位']} | score={r['score']} | {r['tags']}\n")
            out.append("\n- 原因分析：技能标签分只在\"岗位技能 ∩ 候选人技能\"命中时加分；无 ground-truth，无法判定更准或更差。\n")
            ok_cnt += 1
        except Exception as e:
            out.append(f"\n## [失败] {os.path.basename(p)}：{e}\n")
            fail_cnt += 1
    out.append(f"\n## 汇总\n- 成功 {ok_cnt} / 失败 {fail_cnt}\n")
    out_path = os.path.join(EXAMPLES, "skill_ablation.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out)
    print("已写入", out_path)
    print(f"成功 {ok_cnt} / 失败 {fail_cnt}")
    return 1 if fail_cnt else 0


if __name__ == "__main__":
    raise SystemExit(main())