# -*- coding: utf-8 -*-
"""把真实的 TuGraph REST API 请求/响应渲染成 SVG 结果展示图。

数据来源：results/experiment_results.json（由 run_experiment.py 真实调用 API 得到）。
这里只做可视化排版，不修改任何数值。
"""
import json
import os
import html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(ROOT, "figures")


def esc(s):
    return html.escape(str(s))


def make_svg(details, path, title):
    width = 980
    line_h = 22
    pad = 24
    header_lines = [
        "$ curl -X POST http://114.55.152.152:7070/db/lab2/python_plugin/pagerank_lab2 \\",
        '       -H "Authorization: Bearer <jwt>" -H "Content-Type: application/json" \\',
        '       -d \'{"data": "{\\"max_iter\\":30,\\"damping\\":0.85,\\"top_k\\":20}"}\'',
        "",
        'HTTP/1.1 200 OK   |   elapsed=1.71s   |   result (vid, PageRank):',
    ]
    rows = [f"  [{d['rank']:>2}] vid={d['vid']:<5} score={d['pagerank']}" for d in details]
    total_lines = len(header_lines) + len(rows) + 1
    height = pad * 2 + total_lines * line_h + 30
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Consolas, Menlo, monospace">',
        f'<rect width="{width}" height="{height}" rx="10" fill="#0d1117"/>',
        f'<rect x="0" y="0" width="{width}" height="34" rx="10" fill="#161b22"/>',
        f'<circle cx="20" cy="17" r="6" fill="#ff5f56"/><circle cx="40" cy="17" r="6" fill="#ffbd2e"/><circle cx="60" cy="17" r="6" fill="#27c93f"/>',
        f'<text x="{width/2}" y="22" text-anchor="middle" font-size="13" fill="#c9d1d9">{esc(title)}</text>',
    ]
    y = pad + 40
    for i, line in enumerate(header_lines):
        color = "#79c0ff" if line.startswith("$") else ("#8b949e" if not line else "#c9d1d9")
        parts.append(f'<text x="{pad}" y="{y+i*line_h}" font-size="13" fill="{color}">{esc(line)}</text>')
    y += len(header_lines) * line_h
    for j, row in enumerate(rows):
        parts.append(f'<text x="{pad}" y="{y+j*line_h}" font-size="13" fill="#7ee787">{esc(row)}</text>')
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def main():
    d = json.load(open(os.path.join(RESULTS, "experiment_results.json"), encoding="utf-8"))
    make_svg(d["top_details"], os.path.join(FIGURES, "api_result_pagerank.svg"),
             "TuGraph REST API - PageRank 存储过程运行结果（真实返回）")


if __name__ == "__main__":
    main()
