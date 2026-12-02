from Robot_Library import *
from FinalProjectFunctions import *
import time
import cv2
import numpy as np

### Global Variables ###
BlockZLevel = -45



### Initialization ###
robot, HomePosition = Initialize(position=(250, 0, 150, 0))
camera = cv2.VideoCapture(1) #Designates video channel 1 as an object named camera


### Main Program ###
try:
    x_offset = 0
    while x_offset < 40:
        y_offset = 0
        while y_offset < 80:

            robot.move_to(wait=True, position=HomePosition)
            captured_frame = GetFrame(camera)

            hsv_frame = cv2.cvtColor(captured_frame,cv2.COLOR_BGR2HSV)  # Converts all pixels in the captured frames to HSV values

            cv2.imshow("Camera Feed", IdentifyObjects(hsv_frame))  # Displays the captured_frame object in its own designated window
            cv2.waitKey(1)

            SuckItem(robot, (270 + x_offset, -70 - y_offset, BlockZLevel, 0), suck=True)
            SuckItem(robot, (250 + x_offset, 30 - y_offset, BlockZLevel, 0), suck=False)
            y_offset += 20
        x_offset += 20
except KeyboardInterrupt:
    print("Program Terminated Early")
finally:
    time.sleep(5)
    robot.move_to(position=HomePosition)
    camera.release()
    cv2.destroyAllWindows()

