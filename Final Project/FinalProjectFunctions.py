import numpy as np
import cv2
from collections import Counter


"""Global Variables"""
KernalResolution = 7
Lower_Saturation = 70
Upper_Saturation = 255
Lower_Value = 30
Upper_Value = 255
Minimum_Contour_Area = 500
Minimum_Aspect_Ratio = 1.0
Maximum_Aspect_Ratio = 1.25
Minimum_Extent = 0.78
Maximum_Extent = 0.95
Red_Box_Colour = (0, 0, 255)
Yellow_Box_Colour = (0, 255, 255)
Box_Thickness = 2

#The following 4 lines dictate the colour range that will be considered as "red" by the program
lower_red1 = np.array([0, Lower_Saturation, Lower_Value])
upper_red1 = np.array([10, Upper_Saturation, Upper_Value])
lower_red2 = np.array([160, Lower_Saturation, Lower_Value])
upper_red2 = np.array([180, Upper_Saturation, Upper_Value])

#The following 2 lines dictate the colour range that will be considered as "yellow" by the program
lower_yellow = np.array([20, Lower_Saturation, Lower_Value])
upper_yellow = np.array([35, Upper_Saturation, Upper_Value])

kernel = np.ones((KernalResolution, KernalResolution), np.uint8)  # Sets up a kernel for "pixel sifting"

"""Errors"""

class CameraError(RuntimeError):
    """Raised when the camera is missing, busy, or fails to return a frame."""



"""Standard Functions"""

def GetFrame(camera, flush=4):
    for _ in range(flush):
        camera.grab()          # discard buffered frames
    got_image, captured_frame = camera.read()
    if not got_image:
        print("Camera is inactive")
        raise CameraError("Camera is inactive")
    return captured_frame

def IdentifyObjects(passed_frame):
    frame = cv2.cvtColor(passed_frame,cv2.COLOR_BGR2HSV)  # Converts all pixels in the captured frames to HSV values

    # The following 2 lines create colour masks for red and blue
    red_mask = cv2.bitwise_or(cv2.inRange(frame, lower_red1, upper_red1), cv2.inRange(frame, lower_red2, upper_red2))
    yellow_mask = cv2.inRange(frame, lower_yellow, upper_yellow)

    red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel)
    red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_CLOSE, kernel)
    yellow_mask = cv2.morphologyEx(yellow_mask, cv2.MORPH_OPEN, kernel)
    yellow_mask = cv2.morphologyEx(yellow_mask, cv2.MORPH_CLOSE, kernel)

    red_mask_contours, _ = cv2.findContours(red_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    yellow_mask_contours, _ = cv2.findContours(yellow_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    objects = []

    for cnt in red_mask_contours: #This for loop will check each contour to see if it counts as a red square
        if cv2.contourArea(cnt) < Minimum_Contour_Area:
            continue

        area = cv2.contourArea(cnt)
        rectangle = cv2.minAreaRect(cnt)
        (width, height) = rectangle[1]
        rectangle_area = width * height

        if rectangle_area > 0:
            extent = float(area) / rectangle_area
            aspect_ratio = max(width, height) / max(min(width, height), 1)

            if Minimum_Aspect_Ratio < aspect_ratio < Maximum_Aspect_Ratio and Minimum_Aspect_Ratio < aspect_ratio < Maximum_Aspect_Ratio:
                red_square_found = True

                box = cv2.boxPoints(rectangle)
                box = np.int32(box)
                cx, cy = int(rectangle[0][0]), int(rectangle[0][1])

                cv2.drawContours(passed_frame, [box], 0, Red_Box_Colour, Box_Thickness)
                cv2.putText(passed_frame, f"Red Square: {int(rectangle_area)}px", (cx - 40, cy - 20),cv2.FONT_HERSHEY_SIMPLEX, 0.6, Red_Box_Colour, 2)
                objects.append(["Red", cx, cy])

    for cnt in yellow_mask_contours: # This for loop will check each contour to see if it counts as a blue square
        if cv2.contourArea(cnt) < Minimum_Contour_Area:
            continue

        area = cv2.contourArea(cnt)
        rectangle = cv2.minAreaRect(cnt)
        (width, height) = rectangle[1]
        rectangle_area = width * height

        if rectangle_area > 0:
            extent = float(area) / rectangle_area
            aspect_ratio = max(width, height) / max(min(width, height), 1)

            if Minimum_Aspect_Ratio < aspect_ratio < Maximum_Aspect_Ratio and Minimum_Aspect_Ratio < aspect_ratio < Maximum_Aspect_Ratio:
                box = cv2.boxPoints(rectangle)
                box = np.int32(box)
                cx, cy = int(rectangle[0][0]), int(rectangle[0][1])

                cv2.drawContours(passed_frame, [box], 0, Yellow_Box_Colour, Box_Thickness)
                cv2.putText(passed_frame, f"Yellow Square: {int(rectangle_area)}px", (cx - 40, cy - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, Yellow_Box_Colour, 2)
                objects.append(["Yellow", cx, cy])

    return passed_frame, objects

CELL_CENTERS_X = [347, 462, 577]
CELL_CENTERS_Y = [140, 254, 368]
HALF = 50          # half-width of the region sampled in each cell
MIN_PIXELS = 300   # color pixels needed to call a cell occupied

def ReadBoard(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    red = cv2.bitwise_or(cv2.inRange(hsv, lower_red1, upper_red1),
                         cv2.inRange(hsv, lower_red2, upper_red2))
    yellow = cv2.inRange(hsv, lower_yellow, upper_yellow)

    board = []
    for cy in CELL_CENTERS_Y:
        for cx in CELL_CENTERS_X:
            r = cv2.countNonZero(red[cy-HALF:cy+HALF, cx-HALF:cx+HALF])
            y = cv2.countNonZero(yellow[cy-HALF:cy+HALF, cx-HALF:cx+HALF])
            if max(r, y) < MIN_PIXELS:
                board.append(" ")
            else:
                board.append("O" if r > y else "X")
    return board

def ReadBoardStable(camera, frames=7):
    readings = [ReadBoard(GetFrame(camera)) for _ in range(frames)]
    return [Counter(cell[i] for cell in readings).most_common(1)[0][0]
            for i in range(9)]