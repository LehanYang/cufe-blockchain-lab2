// 实验2 - BitcoinOTC 信任网络 PageRank 分析配套 Cypher 语句
// 图项目：lab2（教师测试实例）；节点标签 user(id)，边标签 Trust(rating,time)

// 1) 图规模核验：5881 个用户节点，35593 条信任边
MATCH (n:user) RETURN count(n) AS num_users;
MATCH ()-[e:Trust]->() RETURN count(e) AS num_trust_edges;

// 2) 正负信任分布：正向 32030 条，负向 3563 条
MATCH ()-[e:Trust]->()
RETURN sum(CASE WHEN e.rating > 0 THEN 1 ELSE 0 END) AS positive,
       sum(CASE WHEN e.rating < 0 THEN 1 ELSE 0 END) AS negative;

// 3) PageRank Top-1 用户(内部 vid=26，业务 uid=35)的入边质量
MATCH ()-[e:Trust]->(n:user)
WHERE id(n) = 26
RETURN count(e) AS indegree, avg(e.rating) AS avg_rating,
       sum(CASE WHEN e.rating > 0 THEN 1 ELSE 0 END) AS positive_in,
       sum(CASE WHEN e.rating < 0 THEN 1 ELSE 0 END) AS negative_in;

// 4) 对照：纯入度 Top-20（忽略信任质量，用于与 PageRank 对比）
MATCH ()-[e:Trust]->(n:user)
RETURN id(n) AS vid, n.id AS uid, count(e) AS indegree
ORDER BY indegree DESC LIMIT 20;

// 5) 查询业务 uid 与内部 vid 的映射（vid=26 -> uid=35）
MATCH (n:user) WHERE id(n) = 26 RETURN n.id AS uid;

// 6) 调用内置 PageRank 算法（对比自定义存储过程结果）
CALL algo.pagerank({limit: 20}) YIELD vid, score RETURN vid, score ORDER BY score DESC;
