"""Live camera view with the 9 cell regions that ReadBoard() samples drawn on top.
Use it to line the boxes up with the board, then paste the printed values into
FinalProjectFunctions.py. The robot is NOT used here.

Keys (click the video window first):
    W / A / S / D   move the whole grid up / left / down / right
    Z / X           shrink / widen the spacing between columns
    C / V           shrink / widen the spacing between rows
    - / =           shrink / grow each box
    M               show / hide the red and yellow masks
    P               print the current values
    Q or Esc        quit (prints the values on exit)
"""
from FinalProjectFunctions import *   # cv2, np, color ranges, CELL_CENTERS_X/Y, HALF, MIN_PIXELS

CAMERA_INDEX = 0   # same channel as the main program
STEP = 2           # pixels per key press

# Grid = center cell position + spacing between cells
cx0 = CELL_CENTERS_X[1]
cy0 = CELL_CENTERS_Y[1]
sx = (CELL_CENTERS_X[2] - CELL_CENTERS_X[0]) / 2
sy = (CELL_CENTERS_Y[2] - CELL_CENTERS_Y[0]) / 2
half = HALF
show_masks = False

OUTLINE = {" ": (255, 255, 255), "O": (0, 0, 255), "X": (0, 255, 255)}


def CellCenters():
    xs = [int(round(cx0 + (c - 1) * sx)) for c in range(3)]
    ys = [int(round(cy0 + (r - 1) * sy)) for r in range(3)]
    return xs, ys


def PrintValues():
    xs, ys = CellCenters()
    print("\nPaste into FinalProjectFunctions.py:")
    print(f"CELL_CENTERS_X = {xs}")
    print(f"CELL_CENTERS_Y = {ys}")
    print(f"HALF = {half}")
    print(f"MIN_PIXELS = {MIN_PIXELS}\n")


def Label(img, text, org, color=(255, 255, 255), scale=0.5):
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1)


camera = cv2.VideoCapture(CAMERA_INDEX)
if not camera.isOpened():
    print(f"Could not open camera {CAMERA_INDEX}. Close any other program using it.")
    raise SystemExit

try:
    while True:
        got, frame = camera.read()
        if not got:
            print("Camera returned no frame.")
            break

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        red = cv2.bitwise_or(cv2.inRange(hsv, lower_red1, upper_red1),
                             cv2.inRange(hsv, lower_red2, upper_red2))
        yellow = cv2.inRange(hsv, lower_yellow, upper_yellow)

        h, w = frame.shape[:2]
        view = frame.copy()
        xs, ys = CellCenters()

        for row, cy in enumerate(ys):
            for col, cx in enumerate(xs):
                x1, x2 = max(cx - half, 0), min(cx + half, w)
                y1, y2 = max(cy - half, 0), min(cy + half, h)
                r = cv2.countNonZero(red[y1:y2, x1:x2])
                y = cv2.countNonZero(yellow[y1:y2, x1:x2])

                if max(r, y) < MIN_PIXELS:
                    mark = " "
                else:
                    mark = "O" if r > y else "X"

                cv2.rectangle(view, (cx - half, cy - half), (cx + half, cy + half),
                              OUTLINE[mark], 2)
                cv2.drawMarker(view, (cx, cy), OUTLINE[mark], cv2.MARKER_CROSS, 10, 1)
                Label(view, f"{row * 3 + col}:{mark.strip() or '-'}",
                      (cx - half + 4, cy - half + 16))
                Label(view, f"r{r} y{y}", (cx - half + 4, cy + half - 6), scale=0.4)

        Label(view, f"center=({cx0},{cy0}) spacing=({sx:.0f},{sy:.0f}) half={half}",
              (8, 18), scale=0.5)
        Label(view, "WASD move  ZX/CV spacing  -/= size  M masks  P print  Q quit",
              (8, h - 10), scale=0.45)
        cv2.imshow("Grid check", view)

        if show_masks:
            cv2.imshow("Red mask", red)
            cv2.imshow("Yellow mask", yellow)

        key = cv2.waitKey(1) & 0xFF
        if key == 255:
            continue
        ch = chr(key).lower()

        if key == 27 or ch == "q":
            break
        elif ch == "w":
            cy0 -= STEP
        elif ch == "s":
            cy0 += STEP
        elif ch == "a":
            cx0 -= STEP
        elif ch == "d":
            cx0 += STEP
        elif ch == "z":
            sx -= 1
        elif ch == "x":
            sx += 1
        elif ch == "c":
            sy -= 1
        elif ch == "v":
            sy += 1
        elif ch == "-":
            half = max(5, half - 1)
        elif ch == "=":
            half += 1
        elif ch == "p":
            PrintValues()
        elif ch == "m":
            show_masks = not show_masks
            if not show_masks:
                for name in ("Red mask", "Yellow mask"):
                    try:
                        cv2.destroyWindow(name)
                    except cv2.error:
                        pass
finally:
    PrintValues()
    camera.release()
    cv2.destroyAllWindows()