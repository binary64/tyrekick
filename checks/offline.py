"""Does the app start on a computer without a network?

A `job` check (check-launches.yml): a launch with an empty home folder in a network
namespace that has only a loopback interface.
"""
from checks._launch import launch, with_packages

NAME = "offline"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-launches.yml"
REQUIRES = ["deps"]
SECTION = "Behaviour"
TITLE = "Without a network"
ORDER = 23


def run(ctx):
    facts, seen, here = launch(ctx, "offline")
    if here.run_info.get("interfaces") != "lo":
        raise RuntimeError("the launch was not cut off from the network")
    return {**facts, "stderr_tail": "" if facts["verdict"] == "launched" else seen["stderr_tail"][-600:]}


def render(data, md, record):
    title = f": {md.e(data['window']['title'])}" if data["window"] else ""
    text = {"launched": f"✅ Starts offline{title}",
            "error-dialog": f"❌ Shows an error window offline{title}",
            "running-no-window": "⚠️ Runs offline but opens no window",
            "exited-cleanly-no-window": "⚠️ Exits offline without opening a window",
            "crashed": "❌ Crashes offline"}[data["verdict"]]
    return [text, "", f"<sub>First start with an empty home folder and no network interface.{with_packages(data, md)}</sub>", ""]
