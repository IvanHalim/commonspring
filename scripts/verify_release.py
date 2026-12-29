"""Check the ZIP against source, then bootstrap and test a disposable extracted demo."""
import argparse
import hashlib
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import build_opener, HTTPCookieProcessor, Request
from zipfile import ZipFile

from package_release import FILES, NAME, ROOT, wheel_manifest


def check_archive(path, dest):
    with ZipFile(path) as archive:
        lock=wheel_manifest()
        expected=sorted([f"{NAME}/{name}" for name in FILES]+[f"{NAME}/offline/wheels/{name}" for name in lock])
        if sorted(archive.namelist()) != expected or archive.testzip() is not None:
            raise ValueError("ZIP entries or CRCs differ from the release manifest")
        for name in FILES:
            if archive.read(f"{NAME}/{name}") != (ROOT/name).read_bytes():
                raise ValueError(f"Archived file differs from the working source: {name}")
        for name,expected_hash in lock.items():
            if hashlib.sha256(archive.read(f"{NAME}/offline/wheels/{name}")).hexdigest()!=expected_hash:
                raise ValueError("Offline wheel failed its release hash check: "+name)
        archive.extractall(dest)
    print(f"Verified every byte in {len(expected)} allowlisted files.", flush=True)


def check_startup(root, temp):
    with socket.socket() as picker:
        picker.bind(("127.0.0.1", 0))
        port = picker.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    def get(path, data=None, csrf=None):
        headers = {"Content-Type":"application/json"}
        if csrf:
            headers["X-CSRF-Token"] = csrf
        body = json.dumps(data).encode() if data is not None else None
        with opener.open(Request(url+path,data=body,headers=headers), timeout=3) as response:
            return response.read()
    log_path = temp/"bootstrap.log"
    group = {"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
    with log_path.open("w") as log:
        server = subprocess.Popen([sys.executable,"bootstrap.py","--offline","--demo","--port",str(port)],cwd=root,
                                  stdout=log,stderr=subprocess.STDOUT,**group)
        try:
            deadline = time.monotonic()+240
            while time.monotonic()<deadline and server.poll() is None:
                try:
                    if json.loads(get("/api/health")) == {"status":"ok","version":"0.6.0","money_mode":"simulation"}:
                        break
                except (OSError,URLError):
                    time.sleep(.25)
            else:
                raise RuntimeError("Extracted bootstrap failed.\n"+log_path.read_text()[-4000:])
            assert b"Commonspring" in get("/")
            who=json.loads(get("/api/login",{"email":"maya@commonspring.test","password":"CommonspringDemo1!"}))
            circle=json.loads(get("/api/circles"))[0]["id"]
            detail=json.loads(get("/api/circles/"+circle))
            assert detail["funds"]["available"]==2450000 and detail["funds"]["reconciled"]
            assert len(detail["members"])==6 and detail["accepted_current"]
            assert len(json.loads(get("/api/simulate",{},who["csrf_token"]))["rows"])==12
            assert len(json.loads(get("/api/simulate/terms",{},who["csrf_token"]))["items"])==15
            terms=json.loads(get("/api/circles/"+circle+"/terms"))
            assert terms["terms"]==[] and terms["limits"]["member"]>0
            schema=json.loads(get("/api/openapi.json"))
            assert "/api/needs/{key}/opt-out" in schema["paths"]
            assert not any("veto" in route for route in schema["paths"])
            draft=json.loads(get("/api/circles/"+circle+"/terms",{"policy_version":6,"ends":int(time.time())+30*86400},who["csrf_token"]))
            item=json.loads(get("/api/terms/"+draft["id"]))["term"]
            assert item["policy_version"]==6 and item["voting_hours"]==168 and item["opt_out_hours"]==48
            print("Extracted bootstrap served the UI, authenticated demo, reconciled fund and simulator.",flush=True)
        finally:
            if server.poll() is None:
                if os.name=="nt":
                    server.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    os.killpg(server.pid,signal.SIGINT)
                try:
                    server.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    if os.name=="nt":
                        server.kill()
                    else:
                        os.killpg(server.pid,signal.SIGKILL)
                    server.wait()


def verify(path):
    with tempfile.TemporaryDirectory(prefix="commonspring-release-") as directory:
        temp=Path(directory)
        check_archive(path,temp)
        root=temp/NAME
        sys.path.insert(0,str(root))
        from bootstrap import bundle
        wheels=bundle(root)
        if wheels:
            os.environ["PIP_FIND_LINKS"]=str(wheels)
        os.environ["PIP_NO_INDEX"]="1"
        check_startup(root,temp)
        python=root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        def run(*args,**kwargs):
            return subprocess.run([str(python),*args],cwd=root,**kwargs)
        run("-m","pip","install","--disable-pip-version-check","-q","-r","requirements-dev.txt",check=True)
        run("-m","pip","check",check=True)
        trial=run("scripts/five_members.py",capture_output=True,text=True,check=True)
        assert json.loads(trial.stdout)==json.loads((root/"docs"/"five_members.json").read_text())
        print("Reproduced all eight synthetic five-member outcomes from the extraction.",flush=True)
        run("-m","unittest","discover","-s","tests","-t",".","-q",check=True)
        dest=temp/"backup.sqlite3"
        run("scripts/backup.py",str(dest),check=True)
        with sqlite3.connect(dest) as conn:
            assert conn.execute("PRAGMA user_version").fetchone()[0]==6
            assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
            assert conn.execute("PRAGMA foreign_key_check").fetchall()==[]
            assert conn.execute("SELECT restored FROM environment").fetchone()[0] is not None
            assert not conn.execute("SELECT 1 FROM sessions UNION ALL SELECT 1 FROM session_proof").fetchone()
            assert conn.execute("SELECT SUM(amount) FROM ledger").fetchone()[0]==4400000
        checksum=hashlib.sha256(dest.read_bytes()).digest()
        retry=run("scripts/backup.py",str(dest),capture_output=True,text=True)
        assert retry.returncode and "already exists" in retry.stderr
        assert hashlib.sha256(dest.read_bytes()).digest()==checksum
        print("Extracted tests, backup integrity and overwrite protection passed.",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",nargs="?",type=Path,default=ROOT/(NAME+".zip"))
    verify(parser.parse_args().archive)
