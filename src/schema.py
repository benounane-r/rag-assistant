from dataclasses import dataclass, field
from typing import Optional

@dataclass
class Doc:
    id: str
    source: str            # "lms", "mail", "ois" (later: "attack")
    title: str
    text: str
    date: Optional[str] = None
    author: Optional[str] = None
    course: Optional[str] = None
    meta: dict = field(default_factory=dict)