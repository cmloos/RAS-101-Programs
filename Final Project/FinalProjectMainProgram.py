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
    while x_offset < 100:
        y_offset = 0
        while y_offset < 80:

            robot.move_to(wait=True, position=HomePosition)
            captured_frame = GetFrame(camera)

            updated_frame, objects = IdentifyObjects(captured_frame)

            cv2.imshow("Camera Feed", updated_frame)  # Displays the captured_frame object in its own designated window
            cv2.waitKey(1)
            print(objects)

            # board = ReadBoard(captured_frame)
            # print(board)

            # SuckItem(robot, (270 + x_offset, -70 - y_offset, BlockZLevel, 0), suck=True)
            # SuckItem(robot, (250 + x_offset, 30 - y_offset, BlockZLevel, 0), suck=False)
            time.sleep(1)
            y_offset += 20
        x_offset += 20
except KeyboardInterrupt:
    print("Program Terminated Early")
finally:
    time.sleep(1)
    robot.move_to(position=HomePosition)
    camera.release()
    cv2.destroyAllWindows()