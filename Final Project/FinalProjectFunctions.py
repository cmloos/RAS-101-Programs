import numpy as np
import cv2


"""Global Variables"""
KernalResolution = 7
Lower_Hue = 120
Upper_Hue = 255
Lower_Value = 30
Upper_Value = 255
Minimum_Contour_Area = 500
Minimum_Aspect_Ratio = 1.0
Maximum_Aspect_Ratio = 1.25
Minimum_Extent = 0.78
Maximum_Extent = 0.95
Box_Colour = (0, 255, 0)
Box_Thickness = 2

#The following 4 lines dictate the colour range that will be considered as "red" by the program
lower_red1 = np.array([0, Lower_Hue, Lower_Value])
upper_red1 = np.array([10, Upper_Hue, Upper_Value])
lower_red2 = np.array([160, Lower_Hue, Lower_Value])
upper_red2 = np.array([180, Upper_Hue, Upper_Value])

#The following 2 lines dictate the colour range that will be considered as "blue" by the program
lower_blue = np.array([100, Lower_Hue, Lower_Value])
upper_blue = np.array([130, Upper_Hue, Upper_Value])

kernel = np.ones((KernalResolution, KernalResolution), np.uint8)  # Sets up a kernel for "pixel sifting"

"""Errors"""

class CameraError(RuntimeError):
    """Raised when the camera is missing, busy, or fails to return a frame."""



"""Standard Functions"""

def GetFrame(camera):
    got_image, captured_frame = camera.read()  # Creates a boolean and a frame object based on the output of camera.read()

    if not got_image:  # If no frame was obtained from camera.read(), then this for loop will break the run out of the while loop
        print("Camera is inactive")  # Prints to terminal that the camera is isn't functioning and is the reason for the end of the run
        raise CameraError("Camera is inactive")

    return captured_frame

def IdentifyObjects(frame):
    # The following 2 lines create colour masks for red and blue
    red_mask = cv2.bitwise_or(cv2.inRange(frame, lower_red1, upper_red1), cv2.inRange(frame, lower_red2, upper_red2))
    blue_mask = cv2.inRange(frame, lower_blue, upper_blue)

    red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel)
    red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_CLOSE, kernel)
    blue_mask = cv2.morphologyEx(blue_mask, cv2.MORPH_OPEN, kernel)
    blue_mask = cv2.morphologyEx(blue_mask, cv2.MORPH_CLOSE, kernel)

    red_mask_contours, _ = cv2.findContours(red_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    blue_mask_contours, _ = cv2.findContours(blue_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    red_square_count = 0
    blue_square_count = 0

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

                cv2.drawContours(frame, [box], 0, Box_Colour, Box_Thickness)
                cv2.putText(frame, f"Red Square: {int(rectangle_area)}px", (cx - 40, cy - 20),cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                red_square_count += 1

    for cnt in blue_mask_contours: # This for loop will check each contour to see if it counts as a blue square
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
                blue_square_found = True

                box = cv2.boxPoints(rectangle)
                box = np.int32(box)
                cx, cy = int(rectangle[0][0]), int(rectangle[0][1])

                cv2.drawContours(frame, [box], 0, Box_Colour, Box_Thickness)
                cv2.putText(frame, f"Blue Square: {int(rectangle_area)}px", (cx - 40, cy - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                blue_square_count += 1

    return frame