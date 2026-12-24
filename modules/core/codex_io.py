"""PC helper protocol over an already authenticated SSH session. No model text is executed."""
import json
import sys


def receive():
    line = sys.stdin.buffer.readline(2048)
    if not line.endswith(b"\n"):
        raise ValueError("Missing complete request")
    data = json.loads(line)
    if not isinstance(data,dict):
        raise ValueError("Invalid request")
    return data


def send(data):
    print(json.dumps(data,ensure_ascii=True,allow_nan=False),flush=True)


def session(request):
    opts = receive()
    if set(opts) != {"status","control"} or any(type(v) is not bool for v in opts.values()):
        raise ValueError("Invalid options")
    initial = request("pc_snapshot",**opts)
    send({"readings":initial.get("readings")})
    if not opts["control"]:
        return
    query = receive()
    if set(query) != {"action"} or query["action"] == "none":
        return
    plan = request("pc_prepare",action=query["action"],before=initial["before"])
    send(plan)
    answer = receive()
    if set(answer) != {"confirm"} or type(answer["confirm"]) is not bool:
        raise ValueError("Invalid confirmation")
    send(request("advisor_finish",id=plan["id"],confirm=answer["confirm"]))
