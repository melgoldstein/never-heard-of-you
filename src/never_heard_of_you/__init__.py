"""Take the luck out of fact tests: how much of a score could the letters of the names explain?"""
from .exam import Exam
from .guesser import Birthplaces, Guesser
from .luck import Result, correct, fit_to_crowd

__all__ = ["Birthplaces", "Exam", "Guesser", "Result", "correct", "fit_to_crowd"]
