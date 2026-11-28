from evdev import InputDevice, UInput, list_devices
from devices import VIRTUAL_DEVICE_NAME, is_pointer

KEYBOARD_KEY = ("KEY_LEFTMETA", 125)

def create_virtual_device():
    """Create a uinput device cloned from the first mouse and keyboard found."""
    opened = []
    try:
        mouse, keyboard = None, None

        for path in list_devices():
            try:
                input_device = InputDevice(path)
            except OSError:
                continue
            opened.append(input_device)

            if input_device.name == VIRTUAL_DEVICE_NAME:
                continue

            try:
                keys = input_device.capabilities(verbose=True).get(("EV_KEY", 1), [])
                if mouse is None and is_pointer(input_device):
                    mouse = input_device
            except OSError:
                continue

            if keyboard is None and KEYBOARD_KEY in keys:
                keyboard = input_device

            if mouse and keyboard:
                break

        if mouse is None:
            raise Exception("No mouses found.")

        if keyboard is None:
            raise Exception("No keyboards found.")

        return UInput.from_device(mouse, keyboard, name=VIRTUAL_DEVICE_NAME)
    finally:
        for input_device in opened:
            input_device.close()

def remove_virtual_device(virtual_device):
    try:
        if virtual_device:
            virtual_device.close()
    except OSError:
        pass
