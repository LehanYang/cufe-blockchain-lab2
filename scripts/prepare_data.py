# -*- coding: utf-8 -*-
"""从原始 soc-sign-bitcoinotc.csv.gz 生成 TuGraph 导入文件。

原始字段：src, dst, rating, time（无表头）。
输出：
  import/user.csv  -> uid（去重后的全部用户）
  import/rates.csv -> src, dst, rating, ts, datetime
"""
import csv
import datetime
import gzip
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "soc-sign-bitcoinotc.csv.gz")
OUT_DIR = os.path.join(ROOT, "import")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    users = set()
    edges = []
    with gzip.open(SRC, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            s, d, r, ts = line.split(",")
            s, d = int(s), int(d)
            rating = int(float(r))
            t = float(ts)
            dt = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            users.add(s)
            users.add(d)
            edges.append((s, d, rating, t, dt))

    with open(os.path.join(OUT_DIR, "user.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["uid"])
        for u in sorted(users):
            w.writerow([u])

    with open(os.path.join(OUT_DIR, "rates.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["src", "dst", "rating", "ts", "datetime"])
        w.writerows(edges)

    print("用户数:", len(users), "边数:", len(edges))


if __name__ == "__main__":
    main()
