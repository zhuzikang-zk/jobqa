# -*- coding: utf-8 -*-
"""人岗匹配 v0 评测：读画像 + 招聘库 → 输出 Top-K + 同 K 消融(A/B) + 可选正例召回/人工抽评。

用法：
  py -3.12 eval_match.py                              # 跑 examples/ 下全部画像
  py -3.12 eval_match.py examples/xxx.json            # 指定画像
  py -3.12 eval_match.py --ground-truth G.csv         # 传正例 CSV(公司,岗位)，算 Recall/Precision@K（仅本地，不入库）
"""
import sys, os, json, glob, csv
import pandas as pd
import matcher

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, "examples")


def load_ground_truth(path):
    """读正例 CSV → {(公司, 岗位)} 集合；列名兼容 公司/company、岗位/职位/title。"""
    gt = set()
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            comp = (row.get("公司") or row.get("company") or "").strip()
            title = (row.get("岗位") or row.get("职位") or row.get("title") or "").strip()
            if comp and title:
                gt.add((comp, title))
    return gt


def _keys(df):
    return set(zip(df["公司"], df["岗位"]))


def rp_at_k(df, gt, k):
    """按 公司+岗位 精确匹配，算 Recall@K 与 Precision@K。"""
    if not gt:
        return 0.0, 0.0
    top = df.head(k)
    top_keys = _keys(top)
    found = top_keys & gt
    recall = len(found) / len(gt)
    precision = len(found) / len(top_keys) if len(top_keys) else 0.0
    return recall, precision


def run(profile):
    """返回 (baseline_df, scored_df, 硬条件命中数)；A/B 用同一个 top_k。"""
    df = matcher.load_jobs()
    filtered = matcher.filter_hard(df, profile)
    k = int(profile.get("top_k", 20))
    a = filtered.sort_values(["发布时间_dt", "id"], ascending=[False, True]).head(k)
    b = matcher.score_jobs(filtered, profile).sort_values(["score", "发布时间_dt", "id"], ascending=[False, False, True]).head(k)
    return a, b, len(filtered)


def eval_profile(profile_path, out_lines, gt):
    with open(profile_path, encoding="utf-8") as f:
        profile = json.load(f)
    ok, err = matcher.validate_profile(profile)
    if not ok:
        out_lines.append(f"\n## [失败] {os.path.basename(profile_path)}：{err}\n")
        return "fail"
    out_lines.append(f"\n## {profile['name']}\n\n")
    out_lines.append(
        f"- 条件：城市={profile.get('cities')} 类型={profile.get('recruit_types')} "
        f"学历={profile.get('degrees')} 方向词={profile.get('direction_keywords')} 技能={profile.get('skills')}\n"
    )
    a, b, n = run(profile)
    k = int(profile.get("top_k", 20))
    out_lines.append(f"- 硬条件命中数：**{n}**；Top-K={k}\n")
    if n == 0:
        out_lines.append("- 无匹配结果\n")
        return "ok"

    out_lines.append(f"\n### 消融 B（打分排序）Top-{k}（前 10 条展示）\n\n")
    out_lines.append("| # | 公司 | 岗位 | 城市 | 类型 | 学历 | 发布时间 | score | 命中理由 | 链接 |\n|---|---|---|---|---|---|---|---|---|---|\n")
    for i, (_, r) in enumerate(b.head(10).iterrows(), 1):
        url = r['链接'] or '#'
        out_lines.append(f"| {i} | {r['公司']} | {r['岗位']} | {r['城市']} | {r['类型']} | {r['学历']} | {r['发布时间']} | {r['score']} | {r['tags'] or '—'} | [打开]({url}) |\n")

    out_lines.append(f"\n### 消融 A（只看时间）Top-{k}（前 10 条展示）\n\n")
    out_lines.append("| # | 公司 | 岗位 | 城市 | 发布时间 |\n|---|---|---|---|---|\n")
    for i, (_, r) in enumerate(a.head(10).iterrows(), 1):
        out_lines.append(f"| {i} | {r['公司']} | {r['岗位']} | {r['城市']} | {r['发布时间']} |\n")

    overlap = len(_keys(a) & _keys(b))
    out_lines.append(f"\n- 同 K({k}) 对比：A(时间) 与 B(打分) 重合 **{overlap}** 条（重合少=打分改变排序）。\n")

    if gt:
        out_lines.append("\n### 正例召回（ground-truth 仅本地）\n\n")
        out_lines.append("| K | A-Recall | A-Precision | B-Recall | B-Precision |\n|---|---|---|---|---|\n")
        for kk in (10, 20, 50, 100):
            ar, ap = rp_at_k(a, gt, kk)
            br, bp = rp_at_k(b, gt, kk)
            out_lines.append(f"| {kk} | {ar:.3f} | {ap:.3f} | {br:.3f} | {bp:.3f} |\n")

    out_lines.append("\n### 人工相关性抽评（1–5 分，待填）\n\n")
    out_lines.append("| # | 公司 | 岗位 | 相关性(1-5) | 备注 |\n|---|---|---|---|---|\n")
    for i, (_, r) in enumerate(b.head(10).iterrows(), 1):
        out_lines.append(f"| {i} | {r['公司']} | {r['岗位']} |  |  |\n")
    return "ok"


def main():
    args = sys.argv[1:]
    gt = None
    if "--ground-truth" in args:
        i = args.index("--ground-truth")
        gt = load_ground_truth(args[i + 1])
        args = args[:i] + args[i + 2:]
    paths = args if args else sorted(glob.glob(os.path.join(EXAMPLES, "*.json")))

    out = ["# 人岗匹配 v0 评测结果\n\n",
           f"> 生成时间：{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}\n",
           f"> 数据源 snapshot：{os.path.basename(os.path.dirname(matcher.DB))}\n",
           f"> 正例数：{len(gt) if gt is not None else '未提供'}\n"]

    ok_cnt = fail_cnt = 0
    for p in paths:
        r = eval_profile(p, out, gt)
        if r == "ok":
            ok_cnt += 1
        else:
            fail_cnt += 1

    out.append(f"\n---\n## 汇总\n- 成功：{ok_cnt}　失败/跳过：{fail_cnt}\n")
    out_path = os.path.join(EXAMPLES, "match_eval_example.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out)
    print("已写入", out_path)
    print(f"成功 {ok_cnt} / 失败 {fail_cnt}")
    if fail_cnt > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()