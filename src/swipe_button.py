from dataclasses import dataclass, field

@dataclass
class SwipeButton:
    button: str
    click: list = field(default_factory=list)
    swipe_left: list = field(default_factory=list)
    swipe_right: list = field(default_factory=list)
    swipe_up: list = field(default_factory=list)
    swipe_down: list = field(default_factory=list)
    freeze: bool = False
    scroll: bool = False
    moved: bool = False
    delta: int = 0

    # Runtime state, updated while events are processed.
    pressed: int = 0
    deltaX: int = 0
    deltaY: int = 0
