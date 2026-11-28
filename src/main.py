#!/usr/bin/python3

import asyncio
import copy
import logging
import sys
from evdev import InputDevice, ecodes, list_devices
from systemd.journal import JournalHandler
from devices import is_pointer
from virtual_device import create_virtual_device, remove_virtual_device
from config import read_config_file
from mouse import Mouse

SCAN_INTERVAL = 5  # seconds between scans for new mice

logger = logging.getLogger('mouse-swipe')
virtual_device = None
config_swipe_buttons = []
config_ignore_devices = set()

grabbed = {}     # path -> asyncio.Task processing that mouse's events
ignored = set()  # paths already inspected that are not mice (avoids reopening them on every scan)


def release_mouse(mouse):
    try:
        if mouse.input_device:
            mouse.input_device.ungrab()
            mouse.input_device.close()
    except OSError:
        pass

def grab_mouse(path, input_device):
    """Grab the device and start a task that processes its events."""
    input_device.grab()
    logger.info(f"Mouse found: {input_device.name}")

    mouse = Mouse(input_device.name)
    mouse.input_device = input_device
    mouse.swipe_buttons = copy.deepcopy(config_swipe_buttons)
    grabbed[path] = asyncio.create_task(handle_mouse(path, mouse))

def scan_mouses():
    """Grab only new mice. Devices already grabbed are left untouched."""
    present = set(list_devices())

    # Paths that disappeared may be reused by another device; forget them.
    ignored.intersection_update(present)

    for path in present - set(grabbed) - ignored:
        try:
            input_device = InputDevice(path)
        except OSError:
            continue

        try:
            if input_device.name in config_ignore_devices:
                logger.info(f"Ignoring device: {input_device.name}")
                ignored.add(path)
            elif not is_pointer(input_device):
                ignored.add(path)
            else:
                grab_mouse(path, input_device)
                continue  # ownership of the device moved to the mouse task
        except OSError as e:
            logger.warning(f"Failed to set up {path}: {e}")

        input_device.close()

async def handle_mouse(path, mouse):
    try:
        await task_handle_mouse_events(mouse)
    except OSError:
        # Device disconnected: only this mouse is released, the service keeps running.
        logger.info(f"Mouse disconnected: {mouse.name}")
    finally:
        release_mouse(mouse)
        grabbed.pop(path, None)

def get_button_code(button_name):
    """Get button code from button name (e.g., 'BTN_MIDDLE' or 'BTN_280')"""
    if button_name.startswith('BTN_') and button_name[4:].isdigit():
        # Extract numeric code from BTN_XXX format (e.g., BTN_280 -> 280)
        return int(button_name[4:])
    # Use ecodes mapping for named buttons
    return ecodes.ecodes[button_name]

def emulate_event(event_type, code, value):
    virtual_device.write(event_type, code, value)
    if code == ecodes.REL_WHEEL:
        virtual_device.write(event_type, ecodes.REL_WHEEL_HI_RES, 120 if value > 0 else -120)
    if code == ecodes.REL_HWHEEL:
        virtual_device.write(event_type, ecodes.REL_HWHEEL_HI_RES, 120 if value > 0 else -120)
    virtual_device.syn()

def emulate_key_press(keys):
    for key in keys:
        virtual_device.write(ecodes.EV_KEY, ecodes.ecodes[key], 1)
    virtual_device.syn()

    for key in reversed(keys):
        virtual_device.write(ecodes.EV_KEY, ecodes.ecodes[key], 0)
    virtual_device.syn()

async def task_handle_mouse_events(mouse):
    async for event in mouse.input_device.async_read_loop():
        should_forward = True

        # By default, REL_WHEEL and REL_WHEEL_HI_RES are sent together in one sync.
        # Avoids emulating these two events separately causing duplicated (jumpy) scrolling.
        # Emulate REL_WHEEL_HI_RES properly on emulate_event instead.
        if event.code in (ecodes.REL_WHEEL_HI_RES, ecodes.REL_HWHEEL_HI_RES):
            should_forward = False
        elif event.type == ecodes.EV_REL:  # mouse movement or mouse wheel
            for swipe_button in mouse.swipe_buttons:
                if swipe_button.pressed:
                    if swipe_button.freeze:
                        should_forward = False

                    if event.code == ecodes.REL_X:
                        swipe_button.deltaX += event.value

                        if abs(swipe_button.deltaX) > swipe_button.delta and not swipe_button.moved:
                            swipe_button.moved = True

                        if swipe_button.scroll and swipe_button.moved:
                            emulate_event(ecodes.EV_REL, ecodes.REL_HWHEEL, 1 if event.value > 0 else -1)
                    elif event.code == ecodes.REL_Y:
                        swipe_button.deltaY += event.value

                        if abs(swipe_button.deltaY) > swipe_button.delta and not swipe_button.moved:
                            swipe_button.moved = True

                        if swipe_button.scroll and swipe_button.moved:
                            emulate_event(ecodes.EV_REL, ecodes.REL_WHEEL, -1 if event.value > 0 else 1)
        elif event.type == ecodes.EV_KEY:
            for swipe_button in mouse.swipe_buttons:
                if event.code == get_button_code(swipe_button.button):
                    should_forward = False
                    swipe_button.pressed = event.value

                    if not swipe_button.pressed:
                        if not swipe_button.moved:
                            emulate_key_press(swipe_button.click)
                        elif not swipe_button.scroll:
                            if abs(swipe_button.deltaX) > abs(swipe_button.deltaY):
                                emulate_key_press(swipe_button.swipe_right if swipe_button.deltaX > 0 else swipe_button.swipe_left)
                            else:
                                emulate_key_press(swipe_button.swipe_down if swipe_button.deltaY > 0 else swipe_button.swipe_up)

                        swipe_button.deltaX = 0
                        swipe_button.deltaY = 0
                        swipe_button.moved = False

        if should_forward:
            emulate_event(event.type, event.code, event.value)

async def run():
    try:
        while True:
            scan_mouses()
            await asyncio.sleep(SCAN_INTERVAL)
    finally:
        # Shutdown: release all mice before exiting.
        tasks = list(grabbed.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

if __name__ == "__main__":
    try:
        logger.addHandler(JournalHandler())
        logger.setLevel(logging.INFO)
    except Exception as e:
        print(e)
        sys.exit(1)

    try:
        virtual_device = create_virtual_device()
        config_swipe_buttons, config_ignore_devices = read_config_file()
    except Exception as e:
        logger.info(e)
        sys.exit(1)

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("Exiting..")

    remove_virtual_device(virtual_device)
