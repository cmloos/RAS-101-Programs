from Robot_Library import *
from FinalProjectFunctions import *   # needs GetFrame, ReadBoard, ReadBoardStable
from TicTacToeEngine import (best_move, play, is_over, winner, whose_turn,
                             is_consistent)
import time
import cv2

### Configuration ###
ROBOT_MARK = "O"          # robot plays red O's; human plays yellow X's
HUMAN_MARK = "X"          # (X always moves first, so the human goes first here)
BlockZLevel = -40
HoverZ = 20               # height used by CheckCalibration only

CELL_ROBOT_XY = [
    (325, -35), (325, -85), (325, -135),
    (310, -35), (310, -85), (310, -135),
    (255, -35), (255, -85), (255, -135),
]

# Rotation of the held O when placing, per cell. Top row (0-2) turned 180.
CELL_ROTATION = [-150, -150, -150,
                 0,   0,   0,
                 0,   0,   0]

STACK_XY = (309, 50)
STACK_TOP_Z = -27     # z of the suction point on the top piece
PIECE_HEIGHT = 7      # how much lower the next piece sits after one is removed
MAX_ROBOT_PIECES = 4  # you move first, so the robot never needs more than 4 O's

### Helpers ###
def PickupPosition(n):
    """Position for picking up the n-th piece (0 = top of the stack)."""
    return (STACK_XY[0], STACK_XY[1], STACK_TOP_Z - n * PIECE_HEIGHT)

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
    cx, cy = CELL_ROBOT_XY[cell]
    cr = CELL_ROTATION[cell]
    SuckItem(robot, (px, py, pz, 0), suck=True)
    SuckItem(robot, (cx, cy, BlockZLevel, cr), suck=False)


def CheckCalibration(robot, HomePosition):
    """Hover over every cell and pickup spot so you can check the coordinates."""
    for i, (x, y) in enumerate(CELL_ROBOT_XY):
        print(f"Cell {i}")
        robot.move_to(wait=True, position=(x, y, HoverZ, CELL_ROTATION[i]))
        time.sleep(1)
    for n in (0, MAX_ROBOT_PIECES - 1):
        x, y, z = PickupPosition(n)
        print(f"Pickup {n}")
        robot.move_to(wait=True, position=(x, y, z + 15, 0))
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