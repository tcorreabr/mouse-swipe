import configparser
from devices import VIRTUAL_DEVICE_NAME
from swipe_button import SwipeButton

DEFAULT_IGNORE_DEVICES = {VIRTUAL_DEVICE_NAME}

def _get_array(string, separator="+"):
    if string:
        return list(map(str.strip, string.split(separator)))
    return []

def read_config_file():
    """Return (swipe_buttons, ignore_devices) read from /etc/mouse-swipe.conf."""
    swipe_buttons = []
    ignore_devices = DEFAULT_IGNORE_DEVICES.copy()

    config = configparser.ConfigParser()
    config.read("/etc/mouse-swipe.conf")

    if config.has_section("general"):
        ignore_devices.update(
            _get_array(config["general"].get("ignore_devices"), separator=",")
        )

    for button in config.sections():
        if not button.startswith("BTN_"):
            continue

        section = config[button]
        swipe_button = SwipeButton(button)
        click = _get_array(section.get("click"))
        swipe_button.click = click or [button]
        swipe_button.freeze = section.getboolean("freeze", False)
        swipe_button.scroll = section.getboolean("scroll", False)
        swipe_button.delta = abs(section.getint("delta", 10))
        if not swipe_button.scroll:
            swipe_button.swipe_left = _get_array(section.get("swipe_left"))
            swipe_button.swipe_right = _get_array(section.get("swipe_right"))
            swipe_button.swipe_up = _get_array(section.get("swipe_up"))
            swipe_button.swipe_down = _get_array(section.get("swipe_down"))

        swipe_buttons.append(swipe_button)

    return swipe_buttons, ignore_devices
