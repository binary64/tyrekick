"""The app on a high-resolution screen: the same window at twice the scale.

A `job` check (check-launches.yml): a launch on a 2560x1600 screen with GDK_SCALE=2,
QT_SCALE_FACTOR=2 and, for Electron, --force-device-scale-factor=2. The picture is published
as screenshot-2x.png. Nothing judges it; look for yourself.
"""
from checks._launch import launch, with_packages

NAME = "screenshot"
SCHEMA = 1
PHASE = "job"
WORKFLOW = "check-launches.yml"
REQUIRES = ["deps"]
SECTION = "Behaviour"
TITLE = "On a 2x (HiDPI) screen"
ORDER = 26


def run(ctx):
    facts, _, here = launch(ctx, "hidpi")
    return {**facts, "scale": 2, "screen": {"width": 2560, "height": 1600}, "saved": here.has("2x.png")}


def render(data, md, record):
    if not data["saved"]:
        return ["_No screenshot could be taken._", ""]
    return ["| 1x | 2x |", "| --- | --- |", "| ![at 1x](screenshot.png) | ![at 2x](screenshot-2x.png) |", "",
            f"<sub>1x is the main test. 2x is a separate launch on a 2560×1600 screen; sharp text and the same layout mean it "
            f"scales, tiny or blurry means it doesn't.{with_packages(data, md)}</sub>", ""]
