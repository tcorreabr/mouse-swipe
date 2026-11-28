from dataclasses import dataclass, field
from evdev import InputDevice
from swipe_button import SwipeButton

@dataclass
class Mouse:
    name: str
    input_device: InputDevice | None = None
    swipe_buttons: list[SwipeButton] = field(default_factory=list)
