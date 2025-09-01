from enum import Enum

class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

class Status(str, Enum):
    BACKLOG = "Backlog"
    IN_PROGRESS = "InProgress"
    IN_QA = "InQA"
    DONE = "Done"