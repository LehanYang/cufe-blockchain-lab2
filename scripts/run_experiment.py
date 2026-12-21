# -*- coding: utf-8 -*-
"""实验2 主实验脚本：BitcoinOTC 信任网络上的 PageRank 分析。

流程：
  1. 登录 TuGraph（教师测试实例），核对 lab2 图规模；
  2. 加载 Python 存储过程 pagerank_lab2（源码见 procedures/pagerank_lab2.py）；
  3. 运行 PageRank（多组 damping 参数），取 Top-K；
  4. 对每个 Top 节点回查业务 id、入度（被信任次数）、平均评分、正负评分构成；
  5. 对比 PageRank 排名与单纯入度排名，验证"质量优于数量"；
  6. 全部真实结果写入 results/，并用标准库绘制 SVG 图到 figures/。

仅依赖 Python 标准库 + 本仓库 tugraph_client.py。
"""
import json
import os
import html
import tugraph_client as tc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(ROOT, "figures")
PROC = os.path.join(ROOT, "procedures", "pagerank_lab2.py")
GRAPH = "lab2"
PLUGIN = "pagerank_lab2"


def q(t, script):
    return tc.cypher(t, GRAPH, script)


def val(resp, default=None):
    if isinstance(resp, dict) and "result" in resp:
        return resp["result"]
    return default


def collect_data(t):
    data = {}
    # 图规模
    r = q(t, "MATCH (n:user) RETURN count(n) AS v")
    data["num_vertices"] = val(r, [[0]])[0][0]
    r = q(t, "MATCH ()-[e:Trust]->() RETURN count(e) AS e")
    data["num_edges"] = val(r, [[0]])[0][0]
    # 正负评分统计
    r = q(t, "MATCH ()-[e:Trust]->() RETURN "
            "sum(CASE WHEN e.rating>0 THEN 1 ELSE 0 END) AS pos, "
            "sum(CASE WHEN e.rating<0 THEN 1 ELSE 0 END) AS neg")
    data["pos_edges"], data["neg_edges"] = r["result"][0]

    # 加载存储过程
    code = open(PROC, encoding="utf-8").read()
    load = tc.load_python_plugin(t, GRAPH, PLUGIN, code, read_only=True,
                                 desc="PageRank on BitcoinOTC trust network")
    data["plugin_load"] = load

    # 多组参数运行
    runs = []
    for damping, top_k in [(0.85, 20), (0.5, 20), (0.95, 20)]:
        params = {"max_iter": 30, "damping": damping, "top_k": top_k}
        resp = tc.call_plugin(t, GRAPH, PLUGIN, params, timeout=600)
        raw = resp.get("result") if isinstance(resp, dict) else None
        top = json.loads(raw) if raw else []
        runs.append({"damping": damping, "params": params, "top": top})
    data["runs"] = runs

    # 对主结果(damping=0.85)的 Top 节点做详细回查
    top = runs[0]["top"]
    details = []
    for rank, (vid, score) in enumerate(top, 1):
        uid_r = q(t, f"MATCH (n:user) WHERE id(n)={vid} RETURN n.id AS uid")
        uid = val(uid_r, [[None]])[0][0]
        agg = q(t, f"MATCH ()-[e:Trust]->(n:user) WHERE id(n)={vid} "
                   f"RETURN count(e) AS indeg, avg(e.rating) AS avgrate, "
                   f"sum(CASE WHEN e.rating>0 THEN 1 ELSE 0 END) AS pos, "
                   f"sum(CASE WHEN e.rating<0 THEN 1 ELSE 0 END) AS neg")
        indeg, avgrate, pin, nin = agg["result"][0]
        outdeg_r = q(t, f"MATCH (n:user)-[e:Trust]->() WHERE id(n)={vid} RETURN count(e) AS o")
        outdeg = val(outdeg_r, [[0]])[0][0]
        details.append({
            "rank": rank, "vid": vid, "uid": uid, "pagerank": score,
            "indegree": indeg, "outdegree": outdeg,
            "avg_rating": round(avgrate, 4) if avgrate is not None else None,
            "positive_in": pin, "negative_in": nin,
        })
    data["top_details"] = details

    # 纯入度 Top-20（对照组）
    indeg_top = q(t, "MATCH ()-[e:Trust]->(n:user) "
                     "RETURN id(n) AS vid, n.id AS uid, count(e) AS indeg "
                     "ORDER BY indeg DESC LIMIT 20")
    data["indegree_top"] = indeg_top.get("result", [])
    return data


def esc(s):
    return html.escape(str(s))


def bar_chart_svg(items, title, filename, xlabel, ylabel, color="#2f6fed", width=900):
    """items: [(label, value), ...] 生成横向条形图 SVG。"""
    n = len(items)
    row_h = 30
    top_pad = 60
    left = 150
    plot_w = width - left - 60
    height = top_pad + n * row_h + 40
    maxv = max((v for _, v in items), default=1) or 1
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Microsoft YaHei, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width/2}" y="30" text-anchor="middle" font-size="18" font-weight="bold" fill="#1f2937">{esc(title)}</text>',
    ]
    for i, (label, v) in enumerate(items):
        y = top_pad + i * row_h
        bar_w = (v / maxv) * plot_w
        parts.append(f'<text x="{left-10}" y="{y+20}" text-anchor="end" font-size="12" fill="#374151">{esc(label)}</text>')
        parts.append(f'<rect x="{left}" y="{y+4}" width="{bar_w:.1f}" height="20" rx="3" fill="{color}"/>')
        parts.append(f'<text x="{left+bar_w+8:.1f}" y="{y+20}" font-size="12" fill="#374151">{v}</text>')
    parts.append(f'<text x="{left+plot_w/2}" y="{height-10}" text-anchor="middle" font-size="12" fill="#6b7280">{esc(xlabel)}</text>')
    parts.append('</svg>')
    with open(os.path.join(FIGURES, filename), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def grouped_compare_svg(details, filename):
    """PageRank 得分 vs 入度 双指标对比（分两栏条形）。"""
    n = len(details)
    row_h = 28
    top_pad = 55
    left = 150
    width = 960
    half = (width - left - 40) // 2
    height = top_pad + n * row_h + 40
    maxp = max(d["pagerank"] for d in details) or 1
    maxi = max(d["indegree"] for d in details) or 1
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Microsoft YaHei, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width/2}" y="28" text-anchor="middle" font-size="18" font-weight="bold" fill="#1f2937">PageRank 得分 vs 入度（被信任次数）对比</text>',
        f'<text x="{left+half/2}" y="50" text-anchor="middle" font-size="13" fill="#2f6fed">PageRank 得分</text>',
        f'<text x="{left+half+20+half/2}" y="50" text-anchor="middle" font-size="13" fill="#e0673a">入度（被信任次数）</text>',
    ]
    for i, d in enumerate(details):
        y = top_pad + i * row_h
        label = f"#{d['rank']} uid={d['uid']}"
        parts.append(f'<text x="{left-8}" y="{y+18}" text-anchor="end" font-size="11" fill="#374151">{esc(label)}</text>')
        wp = (d["pagerank"] / maxp) * (half - 20)
        parts.append(f'<rect x="{left}" y="{y+2}" width="{wp:.1f}" height="18" rx="2" fill="#2f6fed"/>')
        parts.append(f'<text x="{left+wp+5:.1f}" y="{y+17}" font-size="10" fill="#374151">{d["pagerank"]}</text>')
        wi = (d["indegree"] / maxi) * (half - 20)
        x2 = left + half + 20
        parts.append(f'<rect x="{x2}" y="{y+2}" width="{wi:.1f}" height="18" rx="2" fill="#e0673a"/>')
        parts.append(f'<text x="{x2+wi+5:.1f}" y="{y+17}" font-size="10" fill="#374151">{d["indegree"]}</text>')
    parts.append('</svg>')
    with open(os.path.join(FIGURES, filename), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def main():
    os.makedirs(RESULTS, exist_ok=True)
    os.makedirs(FIGURES, exist_ok=True)
    t = tc.login()
    print("登录成功，开始收集数据 …")
    data = collect_data(t)
    with open(os.path.join(RESULTS, "experiment_results.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("图规模: %d 点 / %d 边" % (data["num_vertices"], data["num_edges"]))

    details = data["top_details"]
    bar_chart_svg([(f"uid={d['uid']}", d["pagerank"]) for d in details[:15]],
                  "PageRank Top-15 核心用户（damping=0.85）", "pagerank_top15.svg",
                  "PageRank 得分", "得分")
    grouped_compare_svg(details[:15], "pagerank_vs_indegree.svg")
    bar_chart_svg([(f"uid={row[1]}", row[2]) for row in data["indegree_top"][:15]],
                  "对照：纯入度 Top-15（未按信任质量加权）", "indegree_top15.svg",
                  "被信任次数", "入度", color="#e0673a")
    # damping 敏感性：各参数下 Top1 得分
    sens = [(f"damping={r['damping']}", r["top"][0][1] if r["top"] else 0) for r in data["runs"]]
    bar_chart_svg(sens, "阻尼系数 damping 敏感性（Top1 得分）", "damping_sensitivity.svg",
                  "Top1 PageRank 得分", "得分", color="#7c3aed", width=760)
    print("结果已写入 results/ 与 figures/")


if __name__ == "__main__":
    main()
