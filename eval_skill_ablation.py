# -*- coding: utf-8 -*-
"""衔接点1 消融：B（关键词打分）vs B+技能标签分（交集，w=1.0）；Top-K 对照、新增/掉出岗位、典型排名变化 + 多权重敏感性。"""
import os, json, glob, datetime, time
import matcher

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, "examples")


def ranked(filtered, profile, w):
    df = matcher.score_jobs(filtered, profile, w)
    df = df.sort_values(["score", "发布时间_dt", "id"], ascending=[False, False, True])
    return df.head(int(profile.get("top_k", 20)))


def label(r):
    return f"{r['公司']} | {r['岗位']}"


def main():
    t0 = time.time()
    paths = sorted(glob.glob(os.path.join(EXAMPLES, "profile_*.json")))
    out = ["# 技能标签分消融（衔接点1）\n\n",
           f"> 生成时间：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
           f"> 数据源 snapshot：{os.path.basename(os.path.dirname(matcher.DB))}\n",
           "> 说明：本地正例召回未由本仓库评估（shortlist.csv 禁止读），**不能判定增益**，仅报告 Top-K 变化。\n\n"]
    ok_cnt = fail_cnt = 0
    try:
        df = matcher.load_jobs()
    except Exception as e:
        print("加载数据失败:", e)
        return 1
    for p in paths:
        try:
            with open(p, encoding="utf-8") as f:
                profile = json.load(f)
            k = int(profile.get("top_k", 20))
            filtered = matcher.filter_hard(df, profile)
            b = ranked(filtered, profile, 0.0)
            b_ids = list(b["id"])
            b_set = set(b_ids)
            out.append(f"## {profile['name']}\n\n")
            gaps = matcher.candidate_skill_gaps(profile)
            if gaps:
                out.append(f"- 候选人技能词典覆盖缺口：{gaps}\n")
            out.append(f"\n| weight | Top-{k} 与 B 重合 | 新增 | 掉出 |\n|---|---|---|---|\n")
            res = {}
            for w in (0.5, 1.0, 2.0):
                bs = ranked(filtered, profile, w)
                res[w] = bs
                bs_set = set(bs["id"])
                out.append(f"| {w} | {len(b_set & bs_set)} | {len(bs_set - b_set)} | {len(b_set - bs_set)} |\n")

            bs1 = res[1.0]
            bs1_ids = list(bs1["id"])
            bs1_set = set(bs1_ids)
            new_rows = [r for _, r in bs1.iterrows() if r["id"] not in b_set]
            drop_rows = [r for _, r in b.iterrows() if r["id"] not in bs1_set]
            out.append(f"\n### B vs B+（w=1.0）Top-{k} 对照\n\n")
            out.append(f"- 新增（B+ 有、B 无）：{len(new_rows)} 条\n")
            for r in new_rows[:10]:
                out.append(f"  - {label(r)} | score={r['score']} | {r['tags']}\n")
            out.append(f"- 掉出（B 有、B+ 无）：{len(drop_rows)} 条\n")
            for r in drop_rows[:10]:
                out.append(f"  - {label(r)} | score={r['score']} | {r['tags']}\n")

            b_rank = {rid: i + 1 for i, rid in enumerate(b_ids)}
            bs_rank = {rid: i + 1 for i, rid in enumerate(bs1_ids)}
            common = [rid for rid in b_ids if rid in bs_rank]
            changed = sorted([(rid, b_rank[rid], bs_rank[rid]) for rid in common if b_rank[rid] != bs_rank[rid]],
                             key=lambda x: -abs(x[1] - x[2]))
            out.append(f"\n- 典型排名变化（共 {len(changed)} 条，列前 5）：\n")
            for rid, br, sr in changed[:5]:
                r = bs1[bs1["id"] == rid].iloc[0]
                out.append(f"  - {label(r)}：第 {br} → 第 {sr}（score={r['score']}，{r['tags']}）\n")
            out.append("\n- 原因分析：技能标签分只对「岗位技能标签 ∩ 候选人技能」加分；排名上升的岗位是标题/类别/部门命中候选人技能的（看 tags 中“技能标签:”），无命中则不变；无 ground-truth，不能判定增益。\n\n")
            ok_cnt += 1
        except Exception as e:
            out.append(f"\n## [失败] {os.path.basename(p)}：{e}\n")
            fail_cnt += 1
    elapsed = time.time() - t0
    out.append(f"\n## 汇总\n- 成功 {ok_cnt} / 失败 {fail_cnt}；总耗时 {elapsed:.1f}s\n")
    out_path = os.path.join(EXAMPLES, "skill_ablation.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out)
    print("已写入", out_path)
    print(f"成功 {ok_cnt} / 失败 {fail_cnt}，耗时 {elapsed:.1f}s")
    return 1 if fail_cnt else 0


if __name__ == "__main__":
    raise SystemExit(main())