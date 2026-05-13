import time
import os
from media.sensor import *
from media.display import *
from media.media import *
from machine import UART
from machine import FPIOA,Timer
import math

fpioa = FPIOA()

# 将指定引脚配置为 UART 功能
fpioa.set_function(11, FPIOA.UART2_TXD)
fpioa.set_function(12, FPIOA.UART2_RXD)

uart = UART(UART.UART2, baudrate=115200, bits=UART.EIGHTBITS, parity=UART.PARITY_NONE, stop=UART.STOPBITS_ONE)

# 初始化参数
picture_width = 267
picture_height = 160
sensor_id = 2
sensor = None

# 显示模式选择
DISPLAY_MODE = "LCD"

# 根据模式设置显示宽高
if DISPLAY_MODE == "VIRT":
    DISPLAY_WIDTH, DISPLAY_HEIGHT = 1920, 1080
elif DISPLAY_MODE == "LCD":
    DISPLAY_WIDTH, DISPLAY_HEIGHT = 800, 480
elif DISPLAY_MODE == "HDMI":
    DISPLAY_WIDTH, DISPLAY_HEIGHT = 1920, 1080
else:
    raise ValueError("未知的 DISPLAY_MODE，请选择 'VIRT', 'LCD' 或 'HDMI'")

board = [[2 for _ in range(3)] for _ in range(3)]  # 3x3 棋盘状态初始化
board_log = [[2 for _ in range(3)] for _ in range(3)]  # 3x3 棋盘状态初始化
color_threshold = [(40, 51, 15, 55, 1, 40)]
#color_threshold = [(38, 54, 27, 55, 8, 42)]

flag = False
def time_delay(timer):
    global flag              #声明flag为全局变量，若不声明则会在函数内部创建一个新的局部变量
    flag = True         #要事先golobal声明全局变量才可修改
    return flag

tim = Timer(-1)
tim.init(period = 1000,mode = Timer.PERIODIC,callback = time_delay)

flag_blob = True
flag_time = True
time_blob = 0
cx_5 = 0
cy_5 = 0
cx_rect = 0
cy_rect = 0
line_x0 = line_x1 = line_y0 = line_y1 = 0
linenow_x0 = linenow_x1 = linenow_y0 = linenow_y1 = 0
rot_flag = False
theta = 0


def blob_xy():
    global cx_5,cy_5,flag_time,flag_blob,time_blob,line_x0,line_x1,line_y0,line_y1,cy_rect,cx_rect

    img_w = img.width()
    img_h = img.height()

    blobs = img.find_blobs(color_threshold,roi=(110,50,40,40),area_threshold=500, pixels_threshold=200, margin=False)
    if blobs:
        if flag_time:
            time_blob = time.ticks_ms()
            flag_time = False
        for blob in blobs:
            cx_5 = blob.x() + blob.w() // 2  # 色块中心坐标
            cy_5 = blob.y() + blob.h() // 2
#            corner = blob.corners()
#            img.draw_line(corner[0][0],corner[0][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
#            img.draw_line(corner[2][0],corner[2][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
#            img.draw_line(corner[2][0],corner[2][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
#            img.draw_line(corner[0][0],corner[0][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
            img.draw_rectangle(blob.rect())
            if time.ticks_ms() - time_blob > 3000:
                flag_blob = False

    #获取对角线
    rects = img.find_rects(threshold=15000)
    if not rects == None:
        for rect in rects: #for循环遍历列表
            perimeter = 2*(rect.w()+rect.h())
            if 50<rect.x()<100 and 300<perimeter<600 and 20<rect.y()<120:
                cx_rect = rect.x() + rect.w() // 2  # 色块中心坐标
                cy_rect = rect.y() + rect.h() // 2
                corner = rect.corners()
                line_x0 = corner[0][0] / img_w
                line_y0 = corner[0][1] / img_h
                line_x1 = corner[2][0] / img_w
                line_y1 = corner[2][1] / img_h

                #列表中有四个子列表：[ [x1,y1],[x2,y2],[x3,y3],[x4,y4] ],
                #将其中两个子列表坐标代入绘制线段函数即可绘制以子列表1为起点子列表2为终点的线段
                img.draw_line(corner[0][0],corner[0][1],corner[2][0],corner[2][1],color=(0,255,255),thickness=3)
                print(f"{perimeter}")


def rotate_xy():
    global linenow_x0, linenow_y0, linenow_x1, linenow_y1,theta

    if linenow_x0 == linenow_x1 and linenow_y0 == linenow_y1:
        return

    last_img_w = img.width()
    last_img_h = img.height()

    last_x0 = int(line_x0 * last_img_w)
    last_y0 = int(line_y0 * last_img_h)
    last_x1 = int(line_x1 * last_img_w)
    last_y1 = int(line_y1 * last_img_h)

    dx_last = last_x1 - last_x0
    dy_last = last_y1 - last_y0

    dx_now = linenow_x1 - linenow_x0
    dy_now = linenow_y1 - linenow_y0

    if dx_last == 0 or dx_now == 0:
        return

    angle_last = math.atan2(dy_last, dx_last)
    angle_now = math.atan2(dy_now, dx_now)

    theta = angle_now - angle_last






def win_or_lose():
    global board

    # 检查行
    for i in range(3):
        if board[i][0] == board[i][1] == board[i][2] and board[i][0] != 2:
            print("win")
            return True

    # 检查列
    for j in range(3):
        if board[0][j] == board[1][j] == board[2][j] and board[0][j] != 2:
            print("win")
            return True

    # 检查主对角线
    if board[0][0] == board[1][1] == board[2][2] and board[0][0] != 2:
        print("win")
        return True

    # 检查副对角线
    if board[0][2] == board[1][1] == board[2][0] and board[0][2] != 2:
        print("win")
        return True

    return False



def chessboard(color, x, y):
    global cx_5, cy_5, theta, cy_rect, cx_rect, rot_flag

    # 原始偏移量
    row_base = [cy_5-40, cy_5, cy_5+25]
    col_base = [cx_5-40, cx_5, cx_5+25]

    # 动态计算旋转后的边界
    row_offsets = [0, 0, 0]
    col_offsets = [0, 0, 0]

    for i in range(3):
#        if rot_flag:
            # 旋转后的坐标
        col_offsets[i] = cx_rect + (col_base[i] - cx_rect) * math.cos(theta) - (row_base[i] - cy_rect) * math.sin(theta)
        row_offsets[i] = cy_rect + (col_base[i] - cx_rect) * math.sin(theta) + (row_base[i] - cy_rect) * math.cos(theta)
#        else:
#            # 未旋转，直接用原值
#            col_offsets[i] = col_base[i]
#            row_offsets[i] = row_base[i]

    for i in range(3):
        for j in range(3):
            if col_offsets[j] < x < col_offsets[j] + 20 and row_offsets[i] < y < row_offsets[i] + 15:
                board[i][j] = color
                img.draw_string_advanced(x, y, 15, f"{i*3+(j+1)}", color=(255, 255, 255))
#                print(f"{i*3+(j+1)}:{x},{y}+{rot_flag}")
                win_or_lose()
                return

def user_uart(cx, cy):
    global flag
    if flag:
        flag = False
        data = uart.read()

        if data is None:
            return

        if len(data) >= 2 and data[0] == ord('m'):
            uart.write(f"{cx},{cy}".encode())
            # 或者 data = b''  # 赋值为空字节串
        elif len(data) >= 2 and data[0] == ord('1'):
            uart.write(f"{cx},{cy}".encode())
        else:
            uart.write(b"erro")
        data = None  # 清空 data，释放引用


try:
    # 初始化摄像头
    sensor = Sensor(id=sensor_id)
    sensor.reset()
    sensor.set_framesize(width=picture_width, height=picture_height, chn=CAM_CHN_ID_0)
    sensor.set_pixformat(Sensor.RGB565, chn=CAM_CHN_ID_0)
    sensor.auto_focus(1)

    # 初始化显示器
    if DISPLAY_MODE == "VIRT":
        Display.init(Display.VIRT, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, fps=60)
    elif DISPLAY_MODE == "LCD":
        Display.init(Display.ST7701, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, to_ide=True)
    elif DISPLAY_MODE == "HDMI":
        Display.init(Display.LT9611, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, to_ide=True)

    MediaManager.init()
    sensor.run()

    while True:
        os.exitpoint()

        # 捕获图像
        img = sensor.snapshot(chn=CAM_CHN_ID_0)

        if flag_blob:
            blob_xy()
        else:

            rotate_xy()

#            rects = img.find_rects(threshold=15000)
#            if not rects == None:
#                for rect in rects: #for循环遍历列表
#                    perimeter = 2*(rect.w()+rect.h())
#                    if 20<rect.x()<150 and 300<perimeter<650 and 10<rect.y()<100:
#                        corner = rect.corners()
#                        img.draw_line(corner[0][0],corner[0][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
#                        img.draw_line(corner[2][0],corner[2][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
#                        img.draw_line(corner[2][0],corner[2][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
#                        img.draw_line(corner[0][0],corner[0][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
##                        img.draw_line(corner[0][0],corner[0][1],corner[2][0],corner[2][1],color=(0,255,255),thickness=3)

#                        linenow_x0 = corner[0][0]
#                        linenow_y0 = corner[0][1]
#                        linenow_x1 = corner[2][0]
#                        linenow_y1 = corner[2][1]
#                        print(f"{linenow_x0},{linenow_y0},{linenow_x1},{linenow_y1}")

#                        if linenow_x0<80 and linenow_y0<110 and linenow_y1>65:
#                            rot_flag = True
#                        elif linenow_x0>80 and linenow_y0>110 and linenow_y1<45:
#                            rot_flag = False
##                        print(f"{rot_flag}")


            # 识别圆
            circles = img.find_circles(threshold=2500)
            for circle in circles:
                cx = circle.x()
                cy = circle.y()
                radius = circle.r()

                if radius < 15:  # 目前假设小于15的半径为有效圆
                    lab_img = img.get_pixel(cx, cy)

                     ##检查颜色并更新棋盘
                    if 60 < lab_img[0] and 60 < lab_img[1] and 65 < lab_img[2]:  # 白色阈值
                        img.draw_circle(circle.circle(), color=(1, 147, 230), thickness=3)
                        chessboard(1, cx, cy)
                        user_uart(cx,cy)
                            #print(f"识别到白色圆: x={cx}, y={cy}, 颜色={lab_img}")

                    elif lab_img[0] < 55 and lab_img[1] < 55 and lab_img[2] < 55:  # 黑色阈值
                        img.draw_circle(circle.circle(), color=(230, 147, 230), thickness=3)
                        chessboard(0, cx, cy)
                        user_uart(cx,cy)
#                        print(f"识别到黑色圆: x={cx}, y={cy}, 颜色={lab_img}")

            blobs = img.find_blobs(color_threshold, area_threshold=100, pixels_threshold=400, margin=10)
            if blobs:
                for blob in blobs:
                    cx = blob.x() + blob.w() // 2  # 色块中心坐标
                    cy = blob.y() + blob.h() // 2

                    corner = blob.corners()
#                    if rot_flag :
#                        img.draw_line(corner[0][0],corner[0][1],corner[1][0],corner[1][1],color=(255,255,255),thickness = 5)
#                        img.draw_line(corner[2][0],corner[2][1],corner[1][0],corner[1][1],color=(255,255,255),thickness = 5)
#                        img.draw_line(corner[2][0],corner[2][1],corner[3][0],corner[3][1],color=(255,255,255),thickness = 5)
#                        img.draw_line(corner[0][0],corner[0][1],corner[3][0],corner[3][1],color=(255,255,255),thickness = 5)
#                    else:
#                    img.draw_rectangle(blob.rect())

                    chessboard(2, cx, cy)  # 2 表示无棋子
    #                    img.draw_string_advanced(blob.x(), blob.y(), 10, f"({cx},{cy})", color=(255, 255, 255))
                    user_uart(cx,cy)


#            print("当前棋盘状态:", board)
        img.compressed_for_ide()  # 压缩图像
        Display.show_image(img, x=int((DISPLAY_WIDTH - picture_width) / 2), y=int((DISPLAY_HEIGHT - picture_height) / 2))

except KeyboardInterrupt as e:
    print("用户停止: ", e)
except BaseException as e:
    print(f"异常: {e}")
finally:
    if isinstance(sensor, Sensor):
        sensor.stop()
    Display.deinit()
    os.exitpoint(os.EXITPOINT_ENABLE_SLEEP)
    time.sleep_ms(100)
    MediaManager.deinit()
