# -*- coding: utf-8 -*-
"""TuGraph REST API 轻量客户端（仅用 Python 标准库）。

封装实验所需的最小接口集：登录、执行 Cypher、加载 Python 存储过程、调用存储过程。
对应 TuGraph 4.5.x 的 rest_server 路由：
  - POST /login                         {"user","password"} -> {"jwt"}
  - POST /cypher                        {"graph","script","parameters"} -> query result
  - POST /db/{graph}/python_plugin      {"name","read_only","code":[base64],"code_type":"py","version":"v1"}
  - POST /db/{graph}/python_plugin/{p}  {"data":"<param json string>"}
"""
import base64
import json
import urllib.request
import urllib.error

BASE = "http://114.55.152.152:7070"
USER = "admin"
PASSWORD = "!4k87KEnSHMEvWqDf"


def _request(method, path, body=None, token=None, timeout=120):
    url = BASE + path
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
    try:
        return json.loads(raw)
    except Exception:
        return {"raw": raw}


def login():
    r = _request("POST", "/login", {"user": USER, "password": PASSWORD})
    if "jwt" not in r:
        raise RuntimeError("login failed: %r" % r)
    return r["jwt"]


def cypher(token, graph, script, parameters=None, timeout=120):
    body = {"graph": graph, "script": script}
    if parameters is not None:
        body["parameters"] = parameters
    return _request("POST", "/cypher", body, token, timeout=timeout)


def load_python_plugin(token, graph, name, code_text, read_only=True, version="v1", desc=""):
    code_b64 = base64.b64encode(code_text.encode("utf-8")).decode("ascii")
    # TuGraph 4.5 REST 字段名来自 json_convert.h::RestStrings:
    #   CODE="code_base64", NAME="name", READONLY="read_only",
    #   VERSION="version", CODE_TYPE="code_type", DESC="description"
    body = {
        "name": name,
        "read_only": read_only,
        "code_base64": [code_b64],
        "code_type": "py",
        "version": version,
        "description": desc,
    }
    return _request("POST", "/db/%s/python_plugin" % graph, body, token, timeout=120)


def call_plugin(token, graph, name, param_obj, timeout=600):
    data_str = param_obj if isinstance(param_obj, str) else json.dumps(param_obj)
    body = {"data": data_str}
    return _request("POST", "/db/%s/python_plugin/%s" % (graph, name), body, token, timeout=timeout)


def list_plugins(token, graph):
    return _request("GET", "/db/%s/python_plugin" % graph, token=token)


if __name__ == "__main__":
    t = login()
    print("login ok, jwt prefix:", t[:24])
    print("plugins:", list_plugins(t, "lab2"))
