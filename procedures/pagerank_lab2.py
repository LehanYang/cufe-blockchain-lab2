# -*- coding: utf-8 -*-
"""PageRank 存储过程（TuGraph Python Plugin, v1 API）。

在 BitcoinOTC 信任网络上计算每个用户的 PageRank 值，返回 Top-K。
输入参数（JSON 字符串）：{"max_iter": 30, "damping": 0.85, "top_k": 20}
返回：(True, "[[vid, score], ...]")，按得分降序。

算法原理：
  PR(v) = (1-d)/N + d * Σ_{u->v} PR(u)/outdeg(u)
  并用悬挂节点（出度为 0）质量补偿保证概率总和为 1。
"""
import json


def Process(db, input):
    # 1. 解析输入参数
    data = json.loads(input)
    max_iter = int(data.get("max_iter", 20))
    damping = float(data.get("damping", 0.85))
    top_k = int(data.get("top_k", 10))

    # 2. 创建只读事务
    txn = db.CreateReadTxn()

    # 3. 收集全图顶点 ID 并统计出度
    vids = []
    out_deg = {}
    it = txn.GetVertexIterator()
    while it.IsValid():
        vid = it.GetId()
        vids.append(vid)
        deg = 0
        v = txn.GetVertexIterator(vid)
        if v.IsValid():
            eit = v.GetOutEdgeIterator()
            while eit.IsValid():
                deg += 1
                eit.Next()
        out_deg[vid] = deg
        it.Next()

    N = len(vids)
    if N == 0:
        txn.Abort()
        return (True, "[]")

    # 4. 初始化 PageRank 值（均匀分布）
    pr = {vid: 1.0 / N for vid in vids}

    # 5. 迭代计算（Push 模式）
    for _ in range(max_iter):
        new_pr = {vid: (1.0 - damping) / N for vid in vids}
        # 悬挂节点质量
        dangling_mass = sum(pr[vid] for vid in vids if out_deg[vid] == 0) * damping

        it = txn.GetVertexIterator()
        while it.IsValid():
            vid = it.GetId()
            if out_deg[vid] > 0:
                contrib = pr[vid] * damping / out_deg[vid]
                v = txn.GetVertexIterator(vid)
                if v.IsValid():
                    eit = v.GetOutEdgeIterator()
                    while eit.IsValid():
                        dst = eit.GetDst()
                        if dst in new_pr:
                            new_pr[dst] += contrib
                        eit.Next()
            it.Next()

        if dangling_mass > 0:
            share = dangling_mass / N
            for vid in vids:
                new_pr[vid] += share

        diff = sum(abs(new_pr[vid] - pr[vid]) for vid in vids)
        pr = new_pr
        if diff < 1e-6:
            break

    # 6. 释放事务
    txn.Abort()

    # 7. 排序返回 Top-K
    top = sorted(pr.items(), key=lambda x: x[1], reverse=True)[:top_k]
    result = [[vid, round(score, 6)] for vid, score in top]
    return (True, str(result))
