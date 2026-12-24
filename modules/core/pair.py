"""On-device Companion setup for U1 when only HTTP is available. Run in an SSH terminal."""
import getpass
import json
from pathlib import Path
import socket
import stat
import sys
import warnings

SOCKET = Path("/userdata/bespok3d/var/lib/print-companion-accounting/filament-ui-data/camera/pair.sock")


def request(action, **payload):
    import pwd
    info = SOCKET.lstat()
    owner = pwd.getpwnam("lava").pw_uid
    if not owner or info.st_uid != owner or not stat.S_ISSOCK(info.st_mode) or info.st_mode & 0o077:
        raise ValueError("Check the service socket")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(40)
        conn.connect(str(SOCKET))
        conn.sendall(json.dumps(dict(action=action, payload=payload)).encode() + b"\n")
        with conn.makefile("rb") as stream:
            reply = json.loads(stream.readline(80000))
    if not reply.get("ok"):
        raise ValueError("Setup failed")
    return reply["value"]


def alexa():
    mode = input("Alexa: pair / check / off / quit > ").strip()
    if mode == "off":
        request("voice_public_disconnect")
        print("Alexa disconnected.")
        return
    if mode == "pair":
        state = request("voice_public_start")
        print("Say Alexa, open printer helper. Wait. Then say in one breath: My pairing code is", state["code"])
        input("Press Enter after Alexa reads back a verification number: ")
    if mode not in ("pair", "check"):
        return
    state = request("voice_public_check")
    if state.get("verification"):
        answer = input("Enter the four digits Alexa just read aloud, or Enter to cancel: ").strip()
        if answer:
            state = request("voice_public_approve", verification=answer)
    print("Linked." if state.get("linked") else "Not linked.")


def confirm(plan):
    print("Printer action:",plan["action"],ascii(plan["filename"]))
    print("Check the printer and clear the motion area. Calibration may heat and move the machine. Flow saves K.")
    ok = input("Type the action name within 20 seconds to confirm, or Enter to discard: ") == plan["action"]
    result = request("advisor_finish",id=plan["id"],confirm=ok)
    print(result.get("message") or ("Request submitted. Check the U1." if ok else "Discarded."))


def main():
    if sys.argv[1:] == ["codex"]:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        import codex_io
        return codex_io.session(request)
    if not sys.stdin.isatty():
        sys.exit("Use an interactive terminal on your U1.")
    warnings.filterwarnings("error", category=getpass.GetPassWarning)
    if sys.argv[1:] == ["modules"]:
        before = request("module_status")
        print("  ".join(name + " " + state for name, state in before.items()))
        name = input("Module name or Enter to exit > ").strip()
        if not name:
            return
        if before.get(name) not in ("on", "off"):
            sys.exit("Module unavailable.")
        choice = input("Type on or off to apply, Enter to cancel > ").strip()
        if choice in ("on", "off"):
            result = request("module_switch", before=before, changes={name: choice == "on"})
            print(name, result[name])
        return
    if sys.argv[1:] == ["alexa"]:
        return alexa()
    if sys.argv[1:] == ["gpt"]:
        model = input("OpenAI API model: ").strip()
        question = input("Ask one question: ").strip()
        control = input("Allow a proposed action requiring separate confirmation? [y/N] ").strip().lower() == "y"
        status = input("Include print state, progress and temperatures? [y/N] ").strip().lower() == "y"
        if input("Send to OpenAI using your API balance? [y/N] ").strip().lower() != "y":
            return
        token = getpass.getpass("OpenAI API key, one request only: ")
        result = request("advisor_ask",model=model,question=question,key=token,status=status,consent=True,control=control)
        print("".join(c for c in result["answer"] if c.isprintable() or c == "\n"))
        if control and result.get("plan"):
            confirm(result["plan"])
        return
    mode = input("Telegram: pair / settings / off / quit > ").strip()
    if mode == "off":
        request("telegram_settings", enabled=False, controlEnabled=False, errorsEnabled=False)
        print("Notifications and control disabled. Credentials retained.")
        return
    if mode not in ("pair", "settings"):
        return
    if mode == "pair":
        token = getpass.getpass("Bot token (empty keeps the saved one): ")
        request("telegram_settings", botToken=token, chatId="", enabled=False, controlEnabled=False, errorsEnabled=False)
        print("Open this private link and press Start:", request("telegram_pair")["url"])
        input("Press Enter after Start: ")
        print("Linked private chat", request("telegram_connect")["chatId"])
    language = input("Language [en]: ").strip() or "en"
    state = request("telegram_state")
    finish = (input("Send photos after completed prints? [y/N] ").strip().lower() == "y"
              if state["cameraAvailable"] else state["enabled"])
    errors = input("Send errors with a photo when available? [y/N] ").strip().lower() == "y"
    control = input("Allow printer control from the linked private chat? [y/N] ").strip().lower() == "y"
    request("telegram_settings", enabled=finish, errorsEnabled=errors, controlEnabled=control, controlLanguage=language)
    print("Saved.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, EOFError, getpass.GetPassWarning):
        sys.exit("Setup incomplete. Check your account, service, bot and link. Previous steps may have been saved.")
