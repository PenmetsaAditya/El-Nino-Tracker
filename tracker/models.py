from dataclasses import dataclass, field


@dataclass
class Alert:
    key: str  # stable id used to avoid sending the same alert twice
    title: str
    message: str
    urgent: bool = False
    tags: list = field(default_factory=list)
    # Earlier keys this alert updates; if any was already sent, it's not new.
    replaces: list = field(default_factory=list)
    click: str = ""
