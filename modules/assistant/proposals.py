"""Translate a closed set of suggestions into the existing checked U1 operations."""
import secrets
import threading
import time
from b3_moon import Moonraker

from contract import ACTIONS, PLAYER, CAL, FLOW

class Proposals:
    def __init__(self, moon, clock=time.monotonic):
        self.moon, self.clock = moon, clock
        self.pending = {}
        self.lock = threading.Lock()

    def player(self):
        return self.moon.relay("print_player_state",{},timeout=4,expires_at=time.time()+4)

    def prepare(self, owner, action, original):
        if not owner or action not in ACTIONS:
            raise ValueError("Unsupported request")
        filename = ""
        if action in PLAYER:
            current = self.player()
            if (not current.get("currentJob") or current["currentJob"] != original.get("currentJob")
                    or current.get(PLAYER[action]) is not True or original.get(PLAYER[action]) is not True):
                raise ValueError("Print changed or unavailable")
            filename = current["filename"]
            op = "print_player_action"
            args = dict(action=action, currentJob=current["currentJob"], confirmed=True)
        elif action in CAL or action in FLOW:
            name = CAL.get(action,"calibration_run")
            opts = {"heads":FLOW[action], "saveResults":True} if action in FLOW else {}
            token = self.moon.relay(name+"_prepare",opts,timeout=4,expires_at=time.time()+4)["token"]
            if not token:
                raise ValueError("Missing printer confirmation")
            op, args = name+"_start", dict(token=token,confirmed=True)
        else:
            state = self.moon.relay("night_state",{},timeout=4,expires_at=time.time()+4)
            args = {k:state[k] for k in ("revision","start","end","zone")}
            args["mode"] = action.split("_")[1]
            op = "night_configure"
        key = secrets.token_hex(24)
        with self.lock:
            self.pending = {k:v for k,v in self.pending.items() if v[0] != owner and v[1] > self.clock()}
            if len(self.pending) >= 32:
                raise ValueError("Too many plans")
            self.pending[key] = (owner,self.clock()+20,op,args)
        return dict(id=key,action=action,filename=filename)

    def finish(self, owner, body):
        if not owner or set(body) != {"id","confirm"} or type(body["confirm"]) is not bool:
            raise ValueError("Explicit confirmation required")
        with self.lock:
            value = self.pending.get(body["id"])
            if not value or value[0] != owner:
                raise ValueError("Unknown plan")
            _, deadline, op, args = self.pending.pop(body["id"])
        if not body["confirm"]:
            return {"cancelled":True}
        left = min(6,deadline-self.clock())
        if left <= 0:
            raise ValueError("Plan expired")
        result = self.moon.relay(op,args,timeout=left,expires_at=time.time()+left)
        if op == "print_player_action":
            return {"message":result["message"]}
        return {"submitted":True}


plans = Proposals(Moonraker())


def question(owner,payload,ask):
    if payload.get("control") is not True:
        return ask(payload)
    from advisor import validate
    validate(payload)
    before = plans.player()
    result = ask(payload)
    action = result.pop("action")
    if action != "none":
        result["plan"] = plans.prepare(owner,action,before)
    return result
