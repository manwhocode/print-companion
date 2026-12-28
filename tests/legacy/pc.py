"""Opt-in PC tools. SSH uses an existing verified host and key. Does not enroll hosts."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import contract

LOCAL_PORT = 18791
PAIR = "/userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py"
ROOT = Path(__file__).resolve().parent


def address(host):
    ip = ipaddress.IPv4Address(host)
    if not any(ip in ipaddress.ip_network(net) for net in ("192.168.0.0/16","10.0.0.0/8","172.16.0.0/12","100.64.0.0/10")):
        raise ValueError("Use a private printer IP on your LAN or private VPN")
    return str(ip)


def ssh(host, web):
    base = ["ssh","-T","-o","StrictHostKeyChecking=yes","-o","BatchMode=yes",
            "-o","ForwardAgent=no","-o","ConnectTimeout=6","-o","ServerAliveInterval=20",
            "-o","ServerAliveCountMax=2","-o","ExitOnForwardFailure=yes"]
    target = "lava@" + address(host)
    if web:
        return base+["-N","-L",f"127.0.0.1:{LOCAL_PORT}:127.0.0.1:80",target]
    return base+[target,"/usr/bin/python3","-I","-B",PAIR,"codex"]


def codex_exe():
    if os.name == "nt":
        binary = shutil.which("codex.exe",path=os.environ["PATH"])
        if not binary:
            folder = Path(os.environ["APPDATA"])/"npm/node_modules/@openai/codex/node_modules/@openai"
            binary = next(folder.glob("codex-win32-*/vendor/*/bin/codex.exe"),None)
    else:
        binary = shutil.which("codex")
    if not binary:
        raise ValueError("Install and sign in to the Codex CLI first")
    return str(binary)


def consult(question,readings,control):
    with tempfile.TemporaryDirectory() as work:
        schema = json.loads(json.dumps(contract.SCHEMA))
        if not control:
            schema["properties"]["action"]["enum"] = ["none"]
        Path(work,"schema.json").write_text(json.dumps(schema),encoding="utf-8")
        args = [codex_exe(),"exec","--ephemeral","--ignore-user-config","--skip-git-repo-check",
                "--sandbox","read-only","-c",'web_search="disabled"',
                "--output-schema","schema.json","-o","reply.json"]
        for flag in ("shell_tool","unified_exec","plugins","apps","multi_agent","memories"):
            args += ["--disable",flag]
        prompt = contract.PROMPT + "\n" + json.dumps({"question":question,"U1":readings})
        env = {k:v for k,v in os.environ.items() if k not in ("OPENAI_API_KEY","CODEX_API_KEY","OPENAI_BASE_URL")}
        subprocess.run(args+["-"],cwd=work,env=env,input=prompt.encode(),stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,check=True,timeout=90)
        result = contract.parse(Path(work,"reply.json").read_text("utf-8"))
        if result["action"] != "none" and not control:
            raise ValueError("No control permission")
        return result


def exchange(proc, obj):
    proc.stdin.write(json.dumps(obj).encode()+b"\n")
    proc.stdin.flush()
    reply = proc.stdout.readline(8192)
    if not reply.endswith(b"\n"):
        raise ValueError("No complete reply from U1. Check connection and printer state.")
    return json.loads(reply)


def ask(host):
    q = input("Question for Codex: ").strip()
    if not 0 < len(q) <= 1500:
        return
    status = input("Include print status, progress and temperatures? [y/N] ").strip().lower()=="y"
    control = input("Allow a suggestion that requires separate confirmation? [y/N] ").strip().lower()=="y"
    if input("Send this request using your signed-in PC Codex account? [y/N] ").strip().lower()!="y":
        return
    with subprocess.Popen(ssh(host,False),stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        try:
            snapshot = exchange(proc,dict(status=status,control=control))
            readings = snapshot["readings"] if status else None
            result = consult(q,readings,control)
            print("".join(c for c in result["answer"] if c.isprintable() or c=="\n"))
            if not control or result["action"] == "none":
                return
            plan = exchange(proc,{"action":result["action"]})
            if plan["action"] != result["action"]:
                raise ValueError("Action mismatch")
            print("Confirm U1 action",plan["action"],ascii(plan["filename"]))
            print("Check printer, bed and motion area. Calibration can heat and move. Flow saves K.")
            confirm = input("Type the action within 20 seconds to confirm, or Enter to discard: ") == plan["action"]
            print(ascii(exchange(proc,{"confirm":confirm})))
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


def main():
    if len(sys.argv) == 1 and sys.stdin.isatty():
        print(f"Print Companion {Path(__file__).with_name('VERSION').read_text('ascii').strip()} | U1\n1. Codex · вопрос или команда\n2. Интерфейс U1 через SSH")
        mode = {"1":"codex","2":"web"}.get(input("Номер (Enter для выхода): ").strip())
        if not mode:
            return
        sys.argv.extend([mode,input("IP принтера в локальной сети или VPN: ").strip()])
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=("web","codex"))
    parser.add_argument("ip",type=address)
    opt = parser.parse_args()
    if opt.mode=="web":
        print(f"After SSH connects, open http://127.0.0.1:{LOCAL_PORT}/print-companion/#/u1-filaments on this PC. Ctrl+C closes the tunnel.")
        subprocess.run(ssh(opt.ip,True),check=True)
    else:
        ask(opt.ip)


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError,ValueError,KeyError,subprocess.SubprocessError,EOFError):
        sys.exit("Operation incomplete. Check U1 state, tools and login. No automatic retry.")
