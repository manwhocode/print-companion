import json

PLAYER = {"pause":"canPause", "resume":"canResume", "cancel":"canCancel"}
CAL = {"bed":"bed_calibration", "vibration":"vibration_calibration"}
FLOW = {"flow_" + str(i+1):[i] for i in range(4)}
FLOW["flow_all"] = [0,1,2,3]
ACTIONS = (*PLAYER, *CAL, *FLOW, "night_on", "night_off")
SCHEMA = {"type":"object","additionalProperties":False,"required":["answer","action"],
          "properties":{"answer":{"type":"string"},"action":{"type":"string","enum":["none", *ACTIONS]}}}
PROMPT = ("Answer briefly in the user's language about Snapmaker U1. Only propose a single action "
          "if explicitly requested and unambiguous. For questions, unsupported commands, uncertain "
          "targets or multiple requests select none. Never claim execution. flow_N means K calibration "
          "for physical head N and flow_all for all four. night_on/off controls cover fan night mode.")

def parse(text):
    item = json.loads(text)
    if (not isinstance(item,dict) or set(item) != {"answer","action"} or
        not isinstance(item["answer"],str) or not item["answer"].strip() or
        item["action"] not in ("none",*ACTIONS)):
        raise ValueError("Invalid suggestion")
    return item
