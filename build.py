import hashlib
import json
import re
import subprocess
from pathlib import Path

from algebra import TASKS as RA_TASKS
from questions import QUESTIONS
from sql_tasks import TASKS


ROOT = Path(__file__).resolve().parent
COURSE = ROOT.parent
READER = COURSE.parent / "DSC5003-web"
TITLES = ["数据库与ER建模","关系模型与转表","关系代数深水区","SQL查询训练营","约束与触发器","函数依赖与规范化","数据库应用","复杂度与外存","存储与索引","查询执行与代价","并行与MapReduce","事务与并发"]
ICONS = ["🏡","🗃️","🧩","⌨️","🔐","🧬","📮","⏳","🌳","⚙️","☁️","🚦"]


def replace_file(path, content):
    relative = path.relative_to(ROOT)
    operation = f"*** Delete File: {relative}\n" if path.exists() else ""
    patch = "*** Begin Patch\n"+operation+f"*** Add File: {relative}\n"+"".join("+"+line+"\n" for line in content.splitlines())+"*** End Patch\n"
    subprocess.run(["apply_patch"],input=patch,text=True,check=True,cwd=ROOT,capture_output=True)


def build():
    audit = json.loads((READER/"import-audit.json").read_text())
    modules = []
    for entry in sorted((item for item in audit if item.get("chapter")),key=lambda item:item["chapter"]):
        number = entry["chapter"]
        path = COURSE/"materials"/"pdfs"/entry["filename"]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry["sha256"], "原课件身份变化，须重新核对引用"
        text = (COURSE/"converted"/"pdfs"/(entry["filename"]+".md")).read_text()
        split = re.split(r"--- page (\d+) ---\n",text)
        aligned = json.loads((READER/"sources"/"page-translations.json").read_text())
        translated = {}
        for page in range(1,entry["pages"]+1):
            draft = aligned.get(f"{entry['sha256']}:{page}")
            if draft:
                assert len(draft["pairs"])==1
                assert hashlib.sha256(draft["pairs"][0]["english"].encode()).hexdigest()==draft["source_sha256"]
                translated[page] = "\n\n".join(pair["chinese"] for pair in draft.get("pairs",[]))
        pages = [{"number":int(split[index]),"text":split[index+1].strip(),"chinese":translated.get(int(split[index]),"")} for index in range(1,len(split),2)]
        assert len(pages)==entry["pages"]
        modules.append(dict(id=number,title=TITLES[number-1],icon=ICONS[number-1],filename=entry["filename"],sha256=entry["sha256"],pages=pages))
    questions = QUESTIONS+TASKS+RA_TASKS
    identifiers = set()
    for item in questions:
        assert item["id"] not in identifiers
        identifiers.add(item["id"])
        assert item["pages"] and all(1<=page<=len(modules[item["chapter"]-1]["pages"]) for page in item["pages"])
        if item["type"]=="choice":
            assert len(item["options"])==len(item["reasons"])==4
            assert len(set(item["options"]))==4 and 0<=item["answer"]<4
    public = [{key:value for key,value in item.items() if key not in ("solution","reference")} for item in questions]
    report = {"questions":len(questions),"types":{kind:sum(item["type"]==kind for item in questions) for kind in ("choice","sql","ra")},
              "chapters":[dict(chapter=module["id"],title=module["title"],questions=sum(item["chapter"]==module["id"] for item in questions),
                               directly_cited=len({page for item in questions if item["chapter"]==module["id"] for page in item["pages"]}),pages=len(module["pages"])) for module in modules]}
    replace_file(ROOT/"data.js","window.COURSE_DATA="+json.dumps(dict(modules=modules,questions=public,report=report),ensure_ascii=False,separators=(",",":"))+";\n")
    replace_file(ROOT/"coverage.json",json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(report,ensure_ascii=False))


if __name__=="__main__":
    build()
