"""Tic-tac-toe engine. Boards are 9-element lists of "X", "O" or " ",
indexed row-major (0 = top-left, 8 = bottom-right), matching ReadBoard().
!!!DONE BY CLAUDE!!!"""
import random
from functools import lru_cache

WIN_LINES = [
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # rows
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # columns
    (0, 4, 8), (2, 4, 6),             # diagonals
]


def winner(board):
    for a, b, c in WIN_LINES:
        if board[a] != " " and board[a] == board[b] == board[c]:
            return board[a]
    return None


def legal_moves(board):
    return [i for i, cell in enumerate(board) if cell == " "]


def is_over(board):
    return winner(board) is not None or not legal_moves(board)


def other(player):
    return "O" if player == "X" else "X"


def play(board, move, player):
    new = list(board)
    new[move] = player
    return new


def whose_turn(board):
    """X always moves first, so X is up whenever the counts are equal."""
    return "X" if board.count("X") == board.count("O") else "O"


def is_consistent(board):
    """True if the board could have arisen in a real game."""
    x, o = board.count("X"), board.count("O")
    if x - o not in (0, 1):
        return False
    w = winner(board)
    if w == "X" and x != o + 1:
        return False
    if w == "O" and x != o:
        return False
    return True


@lru_cache(maxsize=None)
def _score(board, to_move, me):
    """Score of a position from `me`'s point of view (tuple board for caching).
    Faster wins / slower losses score better."""
    w = winner(board)
    empties = board.count(" ")
    if w == me:
        return 1 + empties
    if w is not None:
        return -(1 + empties)
    if empties == 0:
        return 0
    scores = [
        _score(board[:m] + (to_move,) + board[m + 1:], other(to_move), me)
        for m in range(9) if board[m] == " "
    ]
    return max(scores) if to_move == me else min(scores)


def best_move(board, me):
    """Pick a perfect move for `me`, choosing randomly among equally good ones."""
    t = tuple(board)
    moves = legal_moves(board)
    scored = [
        (_score(t[:m] + (me,) + t[m + 1:], other(me), me), m) for m in moves
    ]
    best = max(s for s, _ in scored)
    return random.choice([m for s, m in scored if s == best])