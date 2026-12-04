from Robot_Library import *
from FinalProjectFunctions import *   # needs GetFrame, ReadBoard, ReadBoardStable
from TicTacToeEngine import (best_move, play, is_over, winner, whose_turn,
                             is_consistent, other, WIN_LINES)
import threading
import time
import traceback
import tkinter as tk
import cv2

########################################################################
# Configuration
# NOTE: carry over any numbers you have tuned in your own copy of this file
# (CELL_ROBOT_XY, PLACE_OFFSET, CELL_ROTATION, PLACE_Z, STACKS).
########################################################################
HoverZ = 20                  # height used by CheckCalibration only
SHOW_MOVE_SECONDS = 2.0      # how long the GUI shows the robot's chosen cell before it moves
RUN_CALIBRATION_ONLY = False # True = hover over every cell/stack once, then stop

CELL_ROBOT_XY = [
    (340, -40), (340, -90), (340, -145),
    (290, -40), (290, -90), (290, -145),
    (235, -40), (235, -90), (235, -145),
]

# (dx, dy) in mm added when placing, per board row (top, middle, bottom),
# keyed by the mark the ROBOT is playing.
PLACE_OFFSET = {
    "O": [(-13, 0),   # top row: piece is rotated, so the off-center grab flips sides
          (15, 0),
          (15, 0)],
    "X": [(0, 0),
          (0, 0),
          (0, 0)],
}

# Rotation of the held piece when placing, per cell, keyed by the robot's mark.
CELL_ROTATION = {
    "O": [-150, -150, -150,
             0,    0,    0,
             0,    0,    0],
    "X": [0, 0, 0,
          0, 0, 0,
          0, 0, 0],
}

# z of the suction point when releasing a piece into a cell
PLACE_Z = {"O": -20, "X": -20}

# Where each kind of spare piece is stacked.
#   top_z: z of the suction point on the top piece
#   piece_height: how much lower the next piece sits after one is removed
#   count: pieces in the stack (O's: 4, X's: 5)
STACKS = {
    "O": {"xy": (309, 50), "top_z": -27, "piece_height": 7, "count": 4},
    "X": {"xy": (290, 120), "top_z": -18.67, "piece_height": 7, "count": 5},
}

# Set once the player picks a piece in the GUI
HUMAN_MARK = None
ROBOT_MARK = None

CELL_NAMES = ["top-left", "top-middle", "top-right",
              "middle-left", "center", "middle-right",
              "bottom-left", "bottom-middle", "bottom-right"]


########################################################################
# GUI
########################################################################
class StopRequested(Exception):
    """Raised inside the game thread when the player closes the window / presses Stop."""


class GameGUI:
    """Tkinter window. The game runs in a worker thread and talks to this class
    through the thread-safe methods below; only the main thread touches tkinter."""

    CELL = 140
    PAD = 20
    BG = "#1b1b1b"
    BOARD_BG = "#2b2b2b"
    X_COLOR = "#f5d000"       # matches the yellow X pieces
    O_COLOR = "#e03030"       # matches the red O pieces
    TARGET_COLOR = "#39ff14"

    def __init__(self):
        self._lock = threading.Lock()
        self._board = [" "] * 9
        self._target = None
        self._status = "Choose your piece to begin."
        self._human = None
        self._robot = None
        self._show_choice = True
        self._show_continue = False
        self._version = 1
        self._drawn_version = 0

        self._stop = threading.Event()
        self._choice = None
        self._choice_event = threading.Event()
        self._continue_event = threading.Event()
        self._thread = None

        self.root = tk.Tk()
        self.root.title("Tic-Tac-Toe Robot")
        self.root.configure(bg=self.BG)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        size = 3 * self.CELL + 2 * self.PAD

        tk.Label(self.root, text="Tic-Tac-Toe Robot", font=("Segoe UI", 20, "bold"),
                 bg=self.BG, fg="white").grid(row=0, column=0, pady=(12, 0))
        self.info_label = tk.Label(self.root, text="", font=("Segoe UI", 12),
                                   bg=self.BG, fg="#aaaaaa")
        self.info_label.grid(row=1, column=0)

        self.choice_frame = tk.Frame(self.root, bg=self.BG)
        tk.Label(self.choice_frame, text="Which piece do you want to play?",
                 font=("Segoe UI", 13), bg=self.BG, fg="white").pack(pady=(6, 4))
        row = tk.Frame(self.choice_frame, bg=self.BG)
        row.pack()
        tk.Button(row, text="Play X  (you go first)", width=22, height=2,
                  bg=self.X_COLOR, command=lambda: self._choose("X")).pack(side="left", padx=6)
        tk.Button(row, text="Play O  (robot goes first)", width=22, height=2,
                  bg=self.O_COLOR, fg="white", command=lambda: self._choose("O")).pack(side="left", padx=6)
        self.choice_frame.grid(row=2, column=0, pady=6)

        self.canvas = tk.Canvas(self.root, width=size, height=size, bg=self.BOARD_BG,
                                highlightthickness=0)
        self.canvas.grid(row=3, column=0, padx=16, pady=8)

        self.status_label = tk.Label(self.root, text="", font=("Segoe UI", 14),
                                     bg=self.BG, fg="white", wraplength=size, justify="center")
        self.status_label.grid(row=4, column=0, pady=(0, 6))

        self.continue_button = tk.Button(self.root, text="Continue", width=18, height=2,
                                         command=self._continue_event.set)
        self.continue_button.grid(row=5, column=0, pady=4)

        tk.Button(self.root, text="Stop game", width=18,
                  command=self._request_stop).grid(row=6, column=0, pady=(4, 14))

    # ---------------- called from the game thread ----------------
    def _set(self, **kw):
        with self._lock:
            for key, value in kw.items():
                setattr(self, "_" + key, value)
            self._version += 1

    def set_board(self, board):
        self._set(board=list(board))

    def set_target(self, cell):
        self._set(target=cell)

    def set_status(self, text):
        self._set(status=text)

    def set_marks(self, human, robot):
        self._set(human=human, robot=robot)

    def check_stop(self):
        if self._stop.is_set():
            raise StopRequested

    def pause(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.check_stop()
            time.sleep(0.05)
        self.check_stop()

    def ask_piece(self):
        """Block until the player clicks Play X or Play O."""
        self._set(show_choice=True, status="Choose your piece to begin.")
        while not self._choice_event.wait(0.1):
            self.check_stop()
        self._set(show_choice=False)
        return self._choice

    def wait_continue(self, message):
        """Show `message` plus a Continue button; block until it is clicked."""
        self._continue_event.clear()
        self._set(status=message, show_continue=True)
        while not self._continue_event.wait(0.1):
            self.check_stop()
        self._set(show_continue=False)

    # ---------------- main thread ----------------
    def _choose(self, mark):
        self._choice = mark
        self._choice_event.set()

    def _request_stop(self):
        self._stop.set()
        self._set(status="Stopping after the current move...")

    def _on_close(self):
        self._request_stop()
        if self._thread is None or not self._thread.is_alive():
            self.root.destroy()

    def _cell_center(self, i):
        r, c = divmod(i, 3)
        return (self.PAD + c * self.CELL + self.CELL // 2,
                self.PAD + r * self.CELL + self.CELL // 2)

    def _draw_mark(self, mark, cx, cy, ghost=False):
        s = 38
        color = self.X_COLOR if mark == "X" else self.O_COLOR
        width = 6 if ghost else 14
        dash = (8, 6) if ghost else None
        if mark == "X":
            for dy in (1, -1):
                self.canvas.create_line(cx - s, cy - dy * s, cx + s, cy + dy * s, fill=color,
                                        width=width, dash=dash, capstyle=tk.ROUND)
        else:
            self.canvas.create_oval(cx - s, cy - s, cx + s, cy + s, outline=color,
                                    width=width, dash=dash)

    def _draw(self, board, target, status, human, robot, show_choice, show_continue):
        c = self.canvas
        c.delete("all")
        p, n = self.PAD, self.CELL

        for i in range(1, 3):                                   # grid lines
            c.create_line(p + i * n, p, p + i * n, p + 3 * n, fill="#888888", width=3)
            c.create_line(p, p + i * n, p + 3 * n, p + i * n, fill="#888888", width=3)

        for i in range(9):
            cx, cy = self._cell_center(i)
            c.create_text(cx - n // 2 + 12, cy - n // 2 + 12, text=str(i),
                          fill="#555555", font=("Segoe UI", 9))
            if board[i] in ("X", "O"):
                self._draw_mark(board[i], cx, cy)

        if target is not None and robot is not None:           # where the robot will place
            cx, cy = self._cell_center(target)
            c.create_rectangle(cx - n // 2 + 6, cy - n // 2 + 6, cx + n // 2 - 6, cy + n // 2 - 6,
                               outline=self.TARGET_COLOR, width=4)
            self._draw_mark(robot, cx, cy, ghost=True)

        for a, b, d in WIN_LINES:                               # winning line
            if board[a] != " " and board[a] == board[b] == board[d]:
                x1, y1 = self._cell_center(a)
                x2, y2 = self._cell_center(d)
                c.create_line(x1, y1, x2, y2, fill="white", width=8, capstyle=tk.ROUND)

        self.status_label.config(text=status)
        if human and robot:
            self.info_label.config(text=f"You: {human}     Robot: {robot}     (X always goes first)")
        if show_choice:
            self.choice_frame.grid()
        else:
            self.choice_frame.grid_remove()
        if show_continue:
            self.continue_button.grid()
        else:
            self.continue_button.grid_remove()

    def _refresh(self):
        with self._lock:
            snapshot = None
            if self._version != self._drawn_version:
                snapshot = (list(self._board), self._target, self._status, self._human,
                            self._robot, self._show_choice, self._show_continue)
                self._drawn_version = self._version
        if snapshot is not None:
            self._draw(*snapshot)
        if self._stop.is_set() and not self._thread.is_alive():
            self.root.destroy()
            return
        self.root.after(100, self._refresh)

    def run(self, thread):
        self._thread = thread
        self._refresh()
        self.root.mainloop()


########################################################################
# Robot / game helpers
########################################################################
def PickupPosition(n):
    """Position for picking up the n-th robot piece (0 = top of the stack)."""
    s = STACKS[ROBOT_MARK]
    return (s["xy"][0], s["xy"][1], s["top_z"] - n * s["piece_height"])


def CellPosition(cell):
    """Robot (x, y) for a cell, including the offset for the piece and row."""
    x, y = CELL_ROBOT_XY[cell]
    dx, dy = PLACE_OFFSET[ROBOT_MARK][cell // 3]
    return (x + dx, y + dy)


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


def CheckCalibration(robot, HomePosition, gui):
    """Hover over every cell and the top/bottom of the robot's stack."""
    Position = type(HomePosition)   # same Position class the library uses

    for i in range(9):
        gui.check_stop()
        gui.set_target(i)
        gui.set_status(f"Calibration: hovering over cell {i} ({CELL_NAMES[i]})")
        x, y = CellPosition(i)
        robot.move_to(wait=True, position=Position(x=x, y=y, z=HoverZ,
                                                   r=CELL_ROTATION[ROBOT_MARK][i]))
        time.sleep(1)
    gui.set_target(None)
    for n in (0, STACKS[ROBOT_MARK]["count"] - 1):
        gui.check_stop()
        gui.set_status(f"Calibration: hovering over stack piece {n}")
        x, y, z = PickupPosition(n)
        robot.move_to(wait=True, position=Position(x=x, y=y, z=z + 15, r=0))
        time.sleep(1)
    robot.move_to(wait=True, position=HomePosition)


def ReadFromHome(robot, HomePosition, camera):
    """Move the arm out of the camera's view, then read a vote-stabilised board."""
    robot.move_to(wait=True, position=HomePosition)
    time.sleep(0.5)
    return ReadBoardStable(camera)


def WaitForHumanMove(robot, HomePosition, camera, confirmed, gui):
    """Block until the board shows one new human piece, seen on two reads in a row
    (so a hand in frame or a half-placed piece doesn't count)."""
    previous = None
    while True:
        gui.check_stop()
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
            gui.set_status("The camera sees a board that isn't a legal move. "
                           "Check the pieces and lighting...")
            previous = None
            gui.pause(1)
            continue
        gui.set_status(f"Your move: place an {HUMAN_MARK} on the board.")
        gui.pause(1)


########################################################################
# Game (runs in a worker thread)
########################################################################
def RunGame(gui):
    global HUMAN_MARK, ROBOT_MARK
    robot = None
    camera = None
    HomePosition = None
    try:
        HUMAN_MARK = gui.ask_piece()
        ROBOT_MARK = other(HUMAN_MARK)
        gui.set_marks(HUMAN_MARK, ROBOT_MARK)
        print(f"You are {HUMAN_MARK}, the robot is {ROBOT_MARK}. X goes first.")

        if STACKS[ROBOT_MARK] is None:
            gui.set_status(f"No stack is configured for the robot's {ROBOT_MARK}'s. "
                           f"Fill in STACKS['{ROBOT_MARK}'] in the file.")
            return
        max_robot_pieces = STACKS[ROBOT_MARK]["count"]

        gui.set_status("Starting the robot...")
        robot, HomePosition = Initialize(position=(250, 0, 150, 0))
        camera = cv2.VideoCapture(0)

        if RUN_CALIBRATION_ONLY:
            CheckCalibration(robot, HomePosition, gui)
            gui.set_status("Calibration finished.")
            return

        pieces_used = 0
        gui.set_status("Reading the board...")
        confirmed = ReadFromHome(robot, HomePosition, camera)
        gui.set_board(confirmed)
        print("Starting board:")
        PrintBoard(confirmed)
        if not is_consistent(confirmed):
            print("Warning: starting board isn't a legal position. Check the camera.")
            gui.wait_continue("The starting board isn't a legal position. Clear or fix the "
                              "board, then click Continue.")
            confirmed = ReadFromHome(robot, HomePosition, camera)
            gui.set_board(confirmed)

        while not is_over(confirmed):
            gui.check_stop()
            robot.clear_alarms()
            if whose_turn(confirmed) == ROBOT_MARK:
                if pieces_used >= max_robot_pieces:
                    gui.set_status("Robot is out of spare pieces!")
                    return
                move = best_move(confirmed, ROBOT_MARK)
                print(f"Robot plays cell {move}")

                # Show the player where the robot wants to place before it moves
                gui.set_target(move)
                gui.set_status(f"Robot ({ROBOT_MARK}) wants to place its piece in the "
                               f"{CELL_NAMES[move]} cell.")
                gui.pause(SHOW_MOVE_SECONDS)

                gui.set_status("Robot is placing its piece...")
                PlacePiece(robot, pieces_used, move)
                pieces_used += 1
                confirmed = play(confirmed, move, ROBOT_MARK)

                # Verify the piece actually landed where expected
                gui.set_status("Checking the board...")
                seen = ReadFromHome(robot, HomePosition, camera)
                if seen != confirmed:
                    print("Camera disagrees with where the robot's piece should be:")
                    PrintBoard(seen)
                    gui.set_board(seen)
                    gui.wait_continue("The camera sees something different from what the robot "
                                      "placed (green box = expected cell). Fix the board or the "
                                      "lighting, then click Continue.")
                    confirmed = ReadFromHome(robot, HomePosition, camera)
                gui.set_target(None)
            else:
                gui.set_status(f"Your move: place an {HUMAN_MARK} on the board.")
                confirmed = WaitForHumanMove(robot, HomePosition, camera, confirmed, gui)

            gui.set_board(confirmed)
            PrintBoard(confirmed)

        result = winner(confirmed)
        if result is None:
            gui.set_status("It's a draw!")
        elif result == ROBOT_MARK:
            gui.set_status("The robot wins!")
        else:
            gui.set_status("You win!")
        print(gui._status)

    except StopRequested:
        print("Program Terminated Early")
        gui.set_status("Stopped.")
    except Exception as error:
        traceback.print_exc()
        gui.set_status(f"Error: {error}")
    finally:
        try:
            if robot is not None and HomePosition is not None:
                time.sleep(1)
                robot.move_to(position=HomePosition)
        except Exception:
            traceback.print_exc()
        if camera is not None:
            camera.release()


if __name__ == "__main__":
    gui = GameGUI()
    game_thread = threading.Thread(target=RunGame, args=(gui,))
    game_thread.start()
    gui.run(game_thread)