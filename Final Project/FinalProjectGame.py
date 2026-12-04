from Robot_Library import *
from FinalProjectFunctions import *   # needs GetFrame, ReadBoard, ReadBoardStable
from TicTacToeEngine import (best_move, play, is_over, winner, whose_turn,
                             is_consistent, other)
import time
import cv2

### Configuration ###
HoverZ = 20               # height used by CheckCalibration only

CELL_ROBOT_XY = [
    (340, -40), (340, -90), (340, -145),
    (290, -40), (290, -90), (290, -145),
    (235, -40), (235, -90), (235, -145),
]

# (dx, dy) in mm added when placing, per board row, keyed by the robot's piece.
PLACE_OFFSET = {
    "O": [(-13, 0),   # top row: piece is rotated, so the off-center grab flips sides
          (15, 0),
          (15, 0)],
    "X": [(0, 0),
          (0, 0),
          (0, 0)],
}
# Per-piece settings, keyed by the mark the ROBOT is playing.
# Rotation of the held piece when placing, per cell (top row of O's is turned).
CELL_ROTATION = {
    "O": [-150, -150, -150,
             0,    0,    0,
             0,    0,    0],
    "X": [0, 0, 0,
          0, 0, 0,
          0, 0, 0],
}

# z of the suction point when releasing a piece into a cell
PLACE_Z = {"O": -40, "X": -40}

# Where each kind of spare piece is stacked.
#   top_z: z of the suction point on the top piece
#   piece_height: how much lower the next piece sits after one is removed
#   count: pieces in the stack (O's: 4, X's: 5)
STACKS = {
    "O": {"xy": (309, 50), "top_z": -27, "piece_height": 7, "count": 4},
    "X": {"xy": (290, 120), "top_z": -18.67, "piece_height": 7, "count": 5},
}

# Set by AskPlayerMark() below, before the robot is initialized
HUMAN_MARK = None
ROBOT_MARK = None


### Helpers ###
def AskPlayerMark():
    """Ask which piece the human wants. X always moves first."""
    while True:
        choice = input("Do you want to play X's or O's? (X goes first) [X/O]: ").strip().upper()
        if choice in ("X", "O"):
            return choice
        print("Please type X or O.")


def PickupPosition(n):
    """Position for picking up the n-th robot piece (0 = top of the stack)."""
    s = STACKS[ROBOT_MARK]
    return (s["xy"][0], s["xy"][1], s["top_z"] - n * s["piece_height"])


def PrintBoard(board):
    for r in range(0, 9, 3):
        print(" " + " | ".join(board[r:r + 3]))
        if r < 6:
            print("---+---+---")
    print()


def IsValidHumanMove(old, new):
    """New board must equal old plus exactly one human piece, nothing else changed."""
    changed = [i for i in range(9) if old[i] != new[i]]
    return (len(changed) == 1
            and old[changed[0]] == " "
            and new[changed[0]] == HUMAN_MARK)


def PlacePiece(robot, pieces_used, cell):
    px, py, pz = PickupPosition(pieces_used)
    cx, cy = CellPosition(cell)
    cr = CELL_ROTATION[ROBOT_MARK][cell]
    SuckItem(robot, (px, py, pz, 0), suck=True)
    SuckItem(robot, (cx, cy, PLACE_Z[ROBOT_MARK], cr), suck=False)


def CheckCalibration(robot, HomePosition):
    """Hover over every cell and the top/bottom of the robot's stack."""
    Position = type(HomePosition)   # same Position class the library uses

    for i in range(9):
        print(f"Cell {i}")
        x, y = CellPosition(i)
        robot.move_to(wait=True, position=Position(x=x, y=y, z=HoverZ,
                                                   r=CELL_ROTATION[ROBOT_MARK][i]))
        time.sleep(1)
    for n in (0, STACKS[ROBOT_MARK]["count"] - 1):
        x, y, z = PickupPosition(n)
        print(f"Pickup {n}")
        robot.move_to(wait=True, position=Position(x=x, y=y, z=z + 15, r=0))
        time.sleep(1)
    robot.move_to(wait=True, position=HomePosition)


def ReadFromHome(robot, HomePosition, camera):
    """Move the arm out of the camera's view, then read a vote-stabilised board."""
    robot.move_to(wait=True, position=HomePosition)
    time.sleep(0.5)
    return ReadBoardStable(camera)


def WaitForHumanMove(robot, HomePosition, camera, confirmed):
    """Block until the board shows one new human piece, seen on two reads in a row
    (so a hand in frame or a half-placed piece doesn't count)."""
    previous = None
    while True:
        board = ReadFromHome(robot, HomePosition, camera)
        if board == confirmed:
            previous = None
        elif IsValidHumanMove(confirmed, board):
            if board == previous:
                return board
            previous = board
        else:
            print("Board doesn't match a legal human move, waiting...")
            PrintBoard(board)
            previous = None
        time.sleep(1)

def CellPosition(cell):
    """Robot (x, y) for a cell, including the offset for the piece and row."""
    x, y = CELL_ROBOT_XY[cell]
    dx, dy = PLACE_OFFSET[ROBOT_MARK][cell // 3]
    return (x + dx, y + dy)


### Game Setup (before the arm moves) ###
HUMAN_MARK = AskPlayerMark()
ROBOT_MARK = other(HUMAN_MARK)
print(f"You are {HUMAN_MARK}, the robot is {ROBOT_MARK}. X goes first.")

if STACKS[ROBOT_MARK] is None:
    raise SystemExit(f"No stack is configured for the robot's {ROBOT_MARK}'s. "
                     f"Fill in STACKS['{ROBOT_MARK}'] at the top of the file.")
MAX_ROBOT_PIECES = STACKS[ROBOT_MARK]["count"]

### Initialization ###
robot, HomePosition = Initialize(position=(250, 0, 150, 0))
camera = cv2.VideoCapture(1)

### Main Program ###
try:
    # Uncomment once to verify your coordinates, then comment out again:
    # CheckCalibration(robot, HomePosition); raise KeyboardInterrupt

    pieces_used = 0
    confirmed = ReadFromHome(robot, HomePosition, camera)
    print("Starting board:")
    PrintBoard(confirmed)
    if not is_consistent(confirmed):
        print("Warning: starting board isn't a legal position. Check the camera.")

    while not is_over(confirmed):
        robot.clear_alarms()
        if whose_turn(confirmed) == ROBOT_MARK:
            if pieces_used >= MAX_ROBOT_PIECES:
                print("Robot is out of spare pieces!")
                break
            move = best_move(confirmed, ROBOT_MARK)
            print(f"Robot plays cell {move}")
            PlacePiece(robot, pieces_used, move)
            pieces_used += 1
            confirmed = play(confirmed, move, ROBOT_MARK)

            # Verify the piece actually landed where expected
            seen = ReadFromHome(robot, HomePosition, camera)
            if seen != confirmed:
                print("Camera disagrees with where the robot's piece should be:")
                PrintBoard(seen)
                input("Fix the board (or the lighting), then press Enter...")
                confirmed = ReadFromHome(robot, HomePosition, camera)
        else:
            print("Your move...")
            confirmed = WaitForHumanMove(robot, HomePosition, camera, confirmed)

        PrintBoard(confirmed)

    result = winner(confirmed)
    if result is None:
        print("Draw!")
    else:
        print("Robot wins!" if result == ROBOT_MARK else "You win!")

except KeyboardInterrupt:
    print("Program Terminated Early")
finally:
    time.sleep(1)
    robot.move_to(position=HomePosition)
    camera.release()
    cv2.destroyAllWindows()