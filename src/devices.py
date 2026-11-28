VIRTUAL_DEVICE_NAME = "mouse-swipe-virtual-device"

def is_pointer(input_device):
    """True if the device has a right button and relative X/Y axes."""
    capabilities = input_device.capabilities(verbose=True)
    keys = capabilities.get(("EV_KEY", 1), [])
    rel_axes = capabilities.get(("EV_REL", 2), [])
    return ("BTN_RIGHT", 273) in keys and ("REL_X", 0) in rel_axes and ("REL_Y", 1) in rel_axes
