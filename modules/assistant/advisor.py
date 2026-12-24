"""Bounded conversation, optional suggestion. Child gets a temporary key via stdin, no account directory."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

_lock = threading.Lock()
MIB = 1024 * 1024


def validate(payload):
    if (not isinstance(payload, dict) or type(payload.get("control",False)) is not bool
            or set(payload)-{"control","history"} != {"consent","model","question","key","status"}
            or payload["consent"] is not True or type(payload["status"]) is not bool
            or not all(isinstance(payload[k],str) for k in ("key","model","question"))
            or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,120}", payload["model"])
            or not re.fullmatch(r"sk-[a-zA-Z0-9_-]{12,500}", payload["key"])
            or not 1 <= len(payload["question"].strip()) <= 1500 or len(payload["question"]) > 1500
            or payload["key"] in payload["question"]):
        raise ValueError("Check GPT input and consent")


    history=payload.get("history",[])
    if (type(history) is not list or len(history)>6
            or any(type(turn) is not dict or set(turn)!={"q","a"} or
                   any(type(v) is not str or len(v)>6000 or payload["key"] in v for v in turn.values())
                   for turn in history)
            or len(json.dumps(payload,ensure_ascii=False).encode())>65536):
        raise ValueError("Check GPT history")


def context(read):
    heaters = ("heater_bed","extruder","extruder1","extruder2","extruder3")
    query = "/printer/objects/query?print_stats=state&display_status=progress&" + "&".join(h+"=temperature" for h in heaters)
    obj = read(query, timeout=2)["status"]
    state = obj["print_stats"]["state"]
    if state not in ("standby","printing","paused","complete","error","cancelled"):
        raise ValueError("Unknown print state")
    return {"state":state, "progress":float(obj["display_status"]["progress"]),
            "celsius":{name:round(float(obj[name]["temperature"]),1) for name in heaters}}


def answer(payload, client, read):
    validate(payload)
    request = {"question":payload["question"]}
    # Earlier model output can never propose or authorize a printer action.
    if payload.get("history") and not payload.get("control"):
        request["previous_messages"] = payload["history"]
    if payload["status"]:
        request["U1"] = context(read)
    body = {
        "model":payload["model"],"store":False,"max_output_tokens":768,
        "instructions":"Answer concisely in the user's language about Snapmaker U1. You have no controls. Never claim to perform an action. Use only supplied readings.",
        "input":json.dumps(request, allow_nan=False, ensure_ascii=False)}
    if payload.get("control"):
        import contract
        body["instructions"] = contract.PROMPT
        body["text"] = {"format":{"type":"json_schema","name":"u1_suggestion","strict":True,"schema":contract.SCHEMA}}
    result = client(payload["key"]).request("responses",body)
    if result.get("status") != "completed":
        raise ValueError("Incomplete response")
    text = "\n".join(part["text"] for item in result["output"] if item.get("type") == "message"
                     for part in item["content"] if part.get("type") == "output_text").strip()
    if not text or len(text) > 6000 or payload["key"] in text:
        raise ValueError("Invalid response")
    return contract.parse(text) if payload.get("control") else {"answer":text}


def capacity():
    if sys.platform != "linux" or not os.geteuid() or os.getuid() != os.geteuid():
        raise ValueError("Expected unprivileged Linux service")
    available = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                     if line.startswith("MemAvailable:"))
    if available < 192 * 1024:
        raise ValueError("Low memory")


def ask(payload):
    validate(payload)
    capacity()
    if not _lock.acquire(blocking=False):
        raise ValueError("GPT busy")
    try:
        job = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve())],
                             input=json.dumps(payload,ensure_ascii=False).encode(), stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, env={"LANG":"C.UTF-8"}, cwd="/", timeout=26, check=True)
        return json.loads(job.stdout)
    finally:
        _lock.release()


def bounded_child():
    import resource
    capacity()
    os.nice(10)
    for code, bound in ((resource.RLIMIT_AS,128*MIB),(resource.RLIMIT_CPU,2),
                        (resource.RLIMIT_NOFILE,32),(resource.RLIMIT_CORE,0)):
        soft, hard = resource.getrlimit(code)
        target = min(n for n in (bound,soft,hard) if n != resource.RLIM_INFINITY)
        resource.setrlimit(code,(target,target))
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    if Path(__file__).resolve().parents[2].name == 'print-companion-assistant':
        sys.path.append(str(Path(__file__).resolve().parents[3] / 'print-companion/files/backend'))
    from b3_openai import OpenAIClient
    from b3_moon import Moonraker
    data = json.loads(sys.stdin.buffer.read(65537))
    print(json.dumps(answer(data,OpenAIClient,Moonraker().api)))


if __name__ == "__main__":
    try:
        bounded_child()
    except Exception:
        sys.exit(1)
