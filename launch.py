import json
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime"


def healthy(address):
    try:
        parsed = urlsplit(address)
        if parsed.scheme!="http" or parsed.hostname!="127.0.0.1":
            return False
        with urllib.request.urlopen(address.rstrip("/")+"/api/health",timeout=1) as response:
            return json.load(response).get("app")=="database-island-v1"
    except (OSError,ValueError):
        return False


def main():
    RUNTIME.mkdir(exist_ok=True)
    ready = RUNTIME/"address.txt"
    address = ready.read_text().strip() if ready.exists() else ""
    if not healthy(address):
        if not (ROOT/"data.js").exists():
            subprocess.run([sys.executable,str(ROOT/"build.py")],check=True)
        port = 55303
        import socket
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1",port))==0:
                port = 0
        with (RUNTIME/"server.log").open("ab") as output:
            subprocess.Popen([sys.executable,str(ROOT/"server.py"),"--port",str(port),"--ready-file",str(ready)],cwd=ROOT,
                             stdin=subprocess.DEVNULL,stdout=output,stderr=output,start_new_session=True)
        for attempt in range(50):
            time.sleep(0.15)
            address = ready.read_text().strip() if ready.exists() else ""
            if healthy(address):
                break
        else:
            raise SystemExit("启动未成功，请查看本目录.runtime/server.log。原有网站未被停止或修改。")
    if "--no-browser" not in sys.argv:
        webbrowser.open(address)
    print(address)


if __name__=="__main__":
    main()
