import argparse
import hashlib
import json
import mimetypes
import re
import sqlite3
import threading
import zipfile
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from algebra import TASKS as RA_TASKS, AlgebraError, evaluate
from questions import QUESTIONS
from sql_tasks import TASKS, SCHEMA, fixtures
from progress_store import ProgressStore, ProgressConflict


ROOT = Path(__file__).resolve().parent
READER = ROOT.parent.parent/"DSC5003-web"
ALL_TASKS = {item["id"]:item for item in TASKS+RA_TASKS}
FIXTURES = fixtures()
COLUMNS = {"Sailors":("sid","sname","rating","age"),"Boats":("bid","bname","color"),
           "Reserves":("sid","bid","day"),"Suppliers":("sid","sname","address"),
           "Parts":("pid","pname","color"),"Catalog":("sid","pid","cost")}
LIMIT = threading.BoundedSemaphore(3)


def connect(data):
    connection = sqlite3.connect(":memory:")
    connection.executescript(SCHEMA)
    for table, rows in data.items():
        if rows:
            connection.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for item in COLUMNS[table])})",rows)
    return connection


def query(sql, data):
    if not isinstance(sql,str) or not sql.strip() or len(sql)>16000:
        raise ValueError("请填写一条不超过16000字符的只读SQL查询。")
    connection = connect(data)
    budget = 0

    def progress():
        nonlocal budget
        budget += 1
        return budget>3000

    def authorizer(action, first, second, database, trigger):
        permitted = {sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_FUNCTION,sqlite3.SQLITE_RECURSIVE}
        if action not in permitted:
            return sqlite3.SQLITE_DENY
        if action==sqlite3.SQLITE_FUNCTION and str(second).lower() in ("load_extension","readfile","writefile"):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorizer)
    connection.set_progress_handler(progress,1000)
    try:
        cursor = connection.execute(sql)
        if cursor.description is None:
            raise ValueError("只允许返回结果集的只读查询。")
        rows = cursor.fetchmany(501)
        if len(rows)>500:
            raise ValueError("结果超过500行，请加条件或先聚合；不是只截断结果后判对。")
        return dict(columns=[item[0] for item in cursor.description],rows=rows,count=len(rows))
    finally:
        connection.close()


def ra_query(expression, data):
    trace = []
    relation = evaluate(expression,{table:(COLUMNS[table],rows) for table,rows in data.items()},trace)
    if len(relation.rows)>500:
        raise ValueError("最终结果超过500行，请收紧查询。RA中间表最多5000行，流水线每步最多预览60行。")
    return dict(columns=relation.columns,rows=sorted(relation.rows,key=repr),count=len(relation.rows),trace=trace)


def normalized(rows):
    return Counter(tuple(round(value,8) if isinstance(value,float) else value for value in row) for row in rows)


def grade(item, expression):
    if item["id"]=="ra-write-all-red-expanded" and re.search(r"\bdivide\s*\(",expression):
        return dict(correct=False,error="本题限制不用divide，请用候选×目标、差集、投影展开。",passed=0,total=len(FIXTURES))
    passed = 0
    preview = None
    for label,data in FIXTURES:
        try:
            actual = ra_query(expression,data) if item["type"]=="ra" else query(expression,data)
            expected = query(item.get("reference",item["solution"]),data)
        except (sqlite3.Error,ValueError,TypeError,RecursionError) as error:
            return dict(correct=False,error=str(error),passed=passed,total=len(FIXTURES),case=label)
        preview = preview or actual
        if len(actual["columns"])!=len(expected["columns"]) or normalized(actual["rows"])!=normalized(expected["rows"]):
            return dict(correct=False,passed=passed,total=len(FIXTURES),case=label,actual=actual,expected=expected,data=data,
                        error="列数、列顺序、值或重复份数与题意不符。空集答案也会检查列数。")
        passed += 1
    return dict(correct=True,passed=passed,total=len(FIXTURES),actual=preview)


def deck_paths(chapter):
    bundled = ROOT/"sources"/"manifest.json"
    if bundled.exists():
        audit = json.loads(bundled.read_text())
        entry = next(item for item in audit if item.get("chapter")==chapter)
        original = ROOT/"sources"/"pdfs"/entry["filename"]
        if hashlib.sha256(original.read_bytes()).hexdigest()!=entry["sha256"]:
            raise ValueError("原课件SHA256变化：已停止展示旧引用，请重新核校。")
        return entry,original,ROOT/"sources"/"previews"/f"T{chapter}.zip"
    audit = json.loads((READER/"import-audit.json").read_text())
    entry = next(item for item in audit if item.get("chapter")==chapter)
    original = ROOT.parent/"materials"/"pdfs"/entry["filename"]
    if hashlib.sha256(original.read_bytes()).hexdigest()!=entry["sha256"]:
        raise ValueError("原课件SHA256变化：已停止展示旧引用，请重新核校。")
    database = (READER/".study-web-data"/"study.sqlite3").resolve()
    with sqlite3.connect(f"file:{database}?mode=ro",uri=True) as connection:
        result = connection.execute("SELECT id FROM decks WHERE sha256=?",(entry["sha256"],)).fetchone()
    return entry,original,READER/".study-web-data"/"visuals"/result[0] if result else None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *arguments):
        pass

    def respond(self, data, status=200, content_type="application/json; charset=utf-8"):
        content = data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def valid_host(self):
        return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host():
            return self.respond({"error":"仅接受本机127.0.0.1访问"},403)
        path = urlsplit(self.path).path
        if path=="/api/health":
            return self.respond({"course":"DSC5003","app":"database-island-v1","diskProgress":getattr(self.server,"progress_store",None) is not None})
        if path=="/api/progress":
            store = getattr(self.server,"progress_store",None)
            if store is None:
                return self.respond({"error":"本次服务未启用磁盘存档"},404)
            try:
                return self.respond(store.read())
            except (OSError,ValueError):
                return self.respond({"error":"本地存档读取失败；未覆盖旧文件，请保留浏览器备份。"},500)
        if path=="/api/schema":
            return self.respond(dict(schema=SCHEMA,data=FIXTURES[0][1],cases=len(FIXTURES)))
        match = re.fullmatch(r"/source/(\d+)/(\d+)/(image|pdf)",path)
        if match:
            chapter,page = map(int,match.groups()[:2])
            try:
                entry,original,visual = deck_paths(chapter)
                if not 1<=page<=entry["pages"]:
                    raise ValueError("页码越界")
                if match[3]=="image" and visual.suffix==".zip":
                    with zipfile.ZipFile(visual) as archive:
                        return self.respond(archive.read(f"page-{page}.webp"),content_type="image/webp")
                target = original if match[3]=="pdf" else visual/f"page-{page}.png"
                return self.respond(target.read_bytes(),content_type="application/pdf" if match[3]=="pdf" else "image/png")
            except (OSError,ValueError,TypeError,StopIteration) as error:
                return self.respond({"error":str(error)},404)
        name = "index.html" if path=="/" else path.lstrip("/")
        if name not in ("index.html","style.css","app.js","visuals.js","data.js","glossary.js"):
            return self.respond({"error":"Not found"},404)
        try:
            return self.respond((ROOT/name).read_bytes(),content_type=(mimetypes.guess_type(name)[0] or "application/octet-stream")+"; charset=utf-8")
        except OSError:
            return self.respond({"error":"文件缺失，请先运行build.py"},404)

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if not self.valid_host() or self.headers.get("Origin")!=origin or self.headers.get("X-Island-Request")!="practice" or self.headers.get("Content-Type")!="application/json":
            return self.respond({"error":"仅接受本网站发起的本机JSON请求"},403)
        try:
            size = int(self.headers.get("Content-Length","0"))
            maximum = 3000000 if urlsplit(self.path).path=="/api/progress" else 24000
            if not 0<size<=maximum:
                return self.respond({"error":"请求体过大或为空"},413)
            body = json.loads(self.rfile.read(size))
            if not isinstance(body,dict):
                raise ValueError("请求必须为对象")
        except (ValueError,TypeError):
            return self.respond({"error":"JSON格式错误"},400)
        if urlsplit(self.path).path=="/api/progress":
            store = getattr(self.server,"progress_store",None)
            if store is None:
                return self.respond({"error":"本次服务未启用磁盘存档"},404)
            try:
                return self.respond(store.write(body.get("state"),body.get("revision")))
            except ProgressConflict as error:
                return self.respond(error.current,409)
            except (OSError,ValueError,TypeError):
                return self.respond({"error":"磁盘存档写入失败；请先导出浏览器备份。"},500)
        if not LIMIT.acquire(blocking=False):
            return self.respond({"error":"练习引擎正忙，请稍后重试"},429)
        try:
            path = urlsplit(self.path).path
            item = ALL_TASKS.get(body.get("id"))
            if path=="/api/solution" and item:
                return self.respond({"solution":item["solution"]})
            expression = body.get("expression","")
            if not isinstance(expression,str):
                raise ValueError("表达式必须是文本")
            if path=="/api/grade" and item:
                return self.respond(grade(item,expression))
            if path=="/api/run":
                return self.respond(ra_query(expression,FIXTURES[0][1]) if body.get("kind")=="ra" else query(expression,FIXTURES[0][1]))
            return self.respond({"error":"未知练习或接口"},404)
        except (sqlite3.Error,ValueError,TypeError,RecursionError) as error:
            return self.respond({"error":str(error)},400)
        finally:
            LIMIT.release()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=55303)
    parser.add_argument("--ready-file")
    parser.add_argument("--state-dir",default=str(ROOT/".runtime"))
    parser.add_argument("--no-persistence",action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    server.progress_store = None if args.no_persistence else ProgressStore(args.state_dir)
    address = f"http://127.0.0.1:{server.server_port}/"
    if args.ready_file:
        Path(args.ready_file).write_text(address)
    print(address,flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
