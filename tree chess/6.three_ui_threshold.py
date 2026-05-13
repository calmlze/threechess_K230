import time, os, gc, sys, urandom
from media.sensor import *
from media.display import *
from media.media import *
from machine import UART
from machine import FPIOA,Timer
import math
from machine import TOUCH


# 初始化参数
picture_width = 267
picture_height = 160
sensor_id = 2
sensor = None

cut_roi = (267, 160, 267, 160)
try:

    sensor = Sensor(id=sensor_id)
    sensor.reset()
    sensor.set_framesize(width=picture_width, height=picture_height, chn=CAM_CHN_ID_0)
    sensor.set_pixformat(Sensor.RGB565, chn=CAM_CHN_ID_0)
    sensor.auto_focus(1)
    sensor.set_hmirror(True)
    sensor.set_vflip(True)



    # 显示模式选择：可以是 "VIRT"、"LCD" 或 "HDMI"
    DISPLAY_MODE = "LCD"

    # 根据模式设置显示宽高
    if DISPLAY_MODE == "VIRT":
        # 虚拟显示器模式
        DISPLAY_WIDTH = ALIGN_UP(1920, 16)
        DISPLAY_HEIGHT = 1080
    elif DISPLAY_MODE == "LCD":
        # 3.1寸屏幕模式
        DISPLAY_WIDTH = 800
        DISPLAY_HEIGHT = 480
    elif DISPLAY_MODE == "HDMI":
        # HDMI扩展板模式
        DISPLAY_WIDTH = 1920
        DISPLAY_HEIGHT = 1080
    else:
        raise ValueError("未知的 DISPLAY_MODE，请选择 'VIRT', 'LCD' 或 'HDMI'")

    # 根据模式初始化显示器
    if DISPLAY_MODE == "VIRT":
        Display.init(Display.VIRT, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, fps=60)
    elif DISPLAY_MODE == "LCD":
        Display.init(Display.ST7701, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, to_ide=True)
    elif DISPLAY_MODE == "HDMI":
        Display.init(Display.LT9611, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, to_ide=True)

    width = DISPLAY_WIDTH
    height = DISPLAY_HEIGHT

    # 初始化媒体管理器
    MediaManager.init()
    sensor.run()

    fps = time.clock()
    # 创建绘制的图像
    img_cam = sensor.snapshot(chn=CAM_CHN_ID_0)
    img = image.Image(width, height, image.RGB565)
    img_threshold = image.Image(width, height, image.RGB565)
    img_threshold.draw_rectangle(0, 0, 800, 480, color=(255, 255, 255), thickness=2, fill=True)

    img.clear()

    # 设置默认画笔颜色和大小
    current_color = (0, 255, 0)  # 默认绿色
    brush_size = 10  # 默认画笔大小

    # 定义画布中的按钮区域
    clear_button_area = (width - 100, 0, 100, 50)  # 清除按钮区域（右上角）
    color_button_area = (0, 0, 130, 50)  # 颜色选择按钮区域（左上角）

    # 实例化 TOUCH 设备 0
    tp = TOUCH(0)

    last_point = None  # 记录上一个触摸点


########################       three   chess          ################################

    '''
     [1] [2] [3]
     [4] [5] [6]
     [7] [8] [9]
    '''

    chessarea_one   = (175,15,150,150)
    chessarea_two   = (325,15,150,150)
    chessarea_three = (475,15,150,150)
    chessarea_four  = (175,165,150,150)
    chessarea_five  = (325,165,150,150)
    chessarea_six   = (475,165,150,150)
    chessarea_seven = (175,315,150,150)
    chessarea_eight = (325,315,150,150)
    chessarea_nine  = (475,315,150,150)

    chesswhite = (255,255,255)
    chessblack = (128,128,128)
    chesscolor = None
    choose_flag = False
    # 0: 空, 1: 有棋子
    # 也可以定义更详细：0:空, 1:白子, 2:黑子
    chess_status = [0] * 9

    delete_num = [] # 专门记录当前哪些格子被画了橙色轮廓

    def chess_choose(x,y):
        global choose_flag
        if 0 <= x <= 120 and 240 <= y <= 320:
            choose_flag = True

    def chess_delete(x, y):
        global delete_num, chess_status
        if 0 <= x <= 120 and 360 <= y <= 440:
            if not delete_num: return

            areas = [
                chessarea_one, chessarea_two, chessarea_three,
                chessarea_four, chessarea_five, chessarea_six,
                chessarea_seven, chessarea_eight, chessarea_nine
            ]

            for index in delete_num:
                area = areas[index]
                center_x = area[0] + 75
                center_y = area[1] + 75

                # 核心：用黑色实心圆覆盖掉原有的棋子和轮廓
                # 半径设为 55 稍微大一点，确保把外圈轮廓也盖得干干净净
                img.draw_circle(center_x, center_y, 55, color=(0, 0, 0), fill=True)

                # 更新逻辑状态
                chess_status[index] = 0

            # 删除完后清空选名单
            delete_num = []
            # 可选：删除后重画一下棋盘线，防止被黑色圆圈盖掉一部分
            draw_chessborad()
#            print("Delete done.")


    def draw_button():
        # 按钮 1: white (y=0, h=80)
        img.draw_rectangle(0, 0, 120, 80, color=(255, 255, 255), thickness=2, fill=True)
        # 25 是 y 偏移量，使其在 0-80 之间居中
        img.draw_string_advanced(25, 25, 30, "white", color=(0, 0, 0), scale=2)

        # 按钮 2: black (y=120, h=80)
        img.draw_rectangle(0, 120, 120, 80, color=(128, 128, 128), thickness=2, fill=True)
        # 120 + 25 = 145
        img.draw_string_advanced(25, 145, 30, "black", color=(255, 255, 255), scale=2)

        # 按钮 3: choose (y=240, h=80)
        img.draw_rectangle(0, 240, 120, 80, color=(222, 127, 55), thickness=2, fill=True)
        # 240 + 25 = 265
        img.draw_string_advanced(15, 265, 30, "choose", color=(255, 255, 255), scale=2)

        # 按钮 4: delete (y=360, h=80)
        img.draw_rectangle(0, 360, 120, 80, color=(55, 127, 222), thickness=2, fill=True)
        # 360 + 25 = 385
        img.draw_string_advanced(15, 385, 30, "delete", color=(255, 255, 255), scale=2)


        img.draw_rectangle(800-120, 360, 120, 80, color=(55, 127, 222), thickness=2, fill=True)
        img.draw_string_advanced(800-110, 385, 30, "调整", color=(255, 255, 255), scale=2)


    def chesscolor_choose(x,y):
        global choose_flag
        global chesscolor,chessblack,chesswhite
        if 0 <= x <= 120 and 0 <= y <= 100:
            chesscolor = chesswhite
            choose_flag = False
        elif 0 <= x <= 120 and 120 <= y <= 210:
            chesscolor = chessblack
            choose_flag = False
            selected_indices = [] # 切换模式时清空名单


    def draw_chessborad():
        img.draw_line(325, 15, 325, 465, color=(255, 255, 255))
        img.draw_line(475, 15, 475, 465, color=(255, 255, 255))
        img.draw_line(175, 165, 625, 165, color=(255, 255, 255))
        img.draw_line(175, 315, 625, 315, color=(255, 255, 255))
        img.draw_rectangle(175, 15, 450, 450, color=(255, 255, 255), thickness=2)

    def check_chessborad(x, y):
            global chesscolor, choose_flag, delete_num
            if chesscolor is None and choose_flag == False: return
            if not (175 <= x <= 625): return

            areas = [
                chessarea_one, chessarea_two, chessarea_three,
                chessarea_four, chessarea_five, chessarea_six,
                chessarea_seven, chessarea_eight, chessarea_nine
            ]

            for index, area in enumerate(areas):
                if area[0] <= x <= area[0] + 150 and area[1] <= y <= area[1] + 150:
                    if choose_flag == False:
                        # 记录棋子颜色：1为白，2为黑
                        chess_status[index] = 1 if chesscolor == chesswhite else 2
                        if index in delete_num: delete_num.remove(index)

                    elif choose_flag == True:
                        # --- 关键修改处：只要状态不为 0 (不管是黑是白)，都允许选中 ---
                        if chess_status[index] > 0:
                            if index not in delete_num:
                                delete_num.append(index)
                    break

    def redraw_existing_chess():
        areas = [
            chessarea_one, chessarea_two, chessarea_three,
            chessarea_four, chessarea_five, chessarea_six,
            chessarea_seven, chessarea_eight, chessarea_nine
        ]
        for index, status in enumerate(chess_status):
            if status != 0:
                area = areas[index]
                c_x, c_y = area[0] + 75, area[1] + 75
                color = chesswhite if status == 1 else chessblack
                img.draw_circle(c_x, c_y, 50, color=color, fill=True)

            # 如果在被选中准备删除的状态，画个橙色圈
            if index in delete_num:
                area = areas[index]
                c_x, c_y = area[0] + 75, area[1] + 75
                img.draw_circle(c_x, c_y, 48, color=(222, 127, 55), thickness=5, fill=False)

    def draw_clear_button():
        # 绘制清除按钮
        img.draw_rectangle(clear_button_area[0], clear_button_area[1], clear_button_area[2], clear_button_area[3], color=(255, 0, 0),fill=True)
        img.draw_string_advanced (clear_button_area[0] + 10, clear_button_area[1] + 10,30, "clear", color=(255, 255, 255), scale=2)

    def check_clear_button(x, y):
        global chess_status
        if clear_button_area[0] <= x <= clear_button_area[0]+clear_button_area[2] and \
           clear_button_area[1] <= y <= clear_button_area[1]+clear_button_area[3]:
            img.clear()
            # 重置所有格子状态为 0
            for i in range(9):
                chess_status[i] = 0

#############################################阈值调节ui########################################################

    touch_counter = 0
    touch_flag = 1
    button_color = (150, 150, 150)
    text_color = (0, 0, 0)
    threshold = [40, 51, 15, 55, 1, 40]
    threshold_current = [0, 255, 0, 255, 0, 255]

    def ui_change(x,y):
        global touch_flag
        if 670 <= x <= 800 and 350 <= y <= 480:
            touch_flag = 2

    def threshold_change(num):
        global threshold, threshold_current
        # 限制 num 的范围，防止计算后的索引超出 0-5
        if num >= 6:
            idx = num - 6
            if 0 <= idx < len(threshold_current):
                threshold_current[idx] = min(255, threshold_current[idx] + 2)
        else:
            idx = num
            if 0 <= idx < len(threshold_current):
                threshold_current[idx] = max(0, threshold_current[idx] - 2)

    def button_threshold():
            global button_color, text_color
            # 1. 基础功能按钮 (返回, 切换, 归位, 保存)
            img_threshold.draw_rectangle(0, 0, 160, 40, color=button_color, fill=True)
            img_threshold.draw_string_advanced(50, 5, 25, "返回", color=text_color)

            img_threshold.draw_rectangle(800-160, 0, 160, 40, color=button_color, fill=True)
            img_threshold.draw_string_advanced(800-110, 5, 25, "切换", color=text_color)

            img_threshold.draw_rectangle(0, 440, 160, 40, color=button_color, fill=True)
            img_threshold.draw_string_advanced(50, 445, 25, "归位", color=text_color)

            img_threshold.draw_rectangle(800-160, 440, 160, 40, color=button_color, fill=True)
            img_threshold.draw_string_advanced(800-110, 445, 25, "保存", color=text_color)

            # 2. 绘制 LAB 调节按钮与文字
            # 定义标签名称
            labels = ["L_MIN", "A_MIN", "B_MIN", "L_MAX", "A_MAX", "B_MAX"]

            # 循环绘制左侧 (减小) 和 右侧 (增大) 按钮
            for i in range(6):
                y_pos = 60 + i * 60
                # 左侧按钮 (对应减小索引 0-5)
                img_threshold.draw_rectangle(0, y_pos, 160, 40, color=button_color, fill=True)
                img_threshold.draw_string_advanced(20, y_pos + 5, 25, labels[i] + " -", color=text_color)

                # 右侧按钮 (对应增大索引 6-11)
                img_threshold.draw_rectangle(800-160, y_pos, 160, 40, color=button_color, fill=True)
                img_threshold.draw_string_advanced(800-140, y_pos + 5, 25, labels[i] + " +", color=text_color)

    def key_choose(x,y):
        global touch_flag
        if x < 160:
            if y < 40: #返回ui
                touch_flag = 1
            if y > 480 - 40: #归位阈值
                threshold_current = [0, 255, 0, 255, 0, 255]
                img_threshold.draw_rectangle(200, 200, 300, 40, color=button_color, thickness=2, fill=True)
                img_threshold.draw_string_advanced(200, 200, 30, "滑块归零", color=text_color)
                time.sleep_ms(500)
            if not y > 60:
                return None
            if (y - 60) % 60 < 40: #修改阈值
                threshold_change((y - 60) // 60)
        elif x > 800-160:
            if y < 40: #右上角无功能
                img_threshold.draw_rectangle(200, 200, 300, 40, color=button_color, thickness=2, fill=True)
                img_threshold.draw_string_advanced(200, 200, 30, "None", color=text_color)
                time.sleep_ms(500)
#                return "None"
            if y > 480 - 40: #保存阈值
                threshold.append([i - 127 for i in threshold_current])
                img_threshold.draw_rectangle(200, 200, 300, 40, color=button_color, thickness=2, fill=True)
                img_threshold.draw_string_advanced(200, 200, 30, "保存成功", color=text_color)
                print(f"{threshold}")
                time.sleep_ms(500)
            if not y > 60:
                return None
            if (y - 60) % 60 < 40:
                threshold_change((y - 60) // 60 + 6)
        return None



#    def threshold_change(ix,iy):




    while True:
            fps.tick()
            os.exitpoint()

            img_cam = sensor.snapshot(chn=CAM_CHN_ID_0)
#            img_cam = img_cam.copy(roi=cut_roi)

            img_threshold.draw_image(img_cam, (800-img_cam.width()) // 2, (480-img_cam.height()) // 2)

            # 读取触摸点
            points = tp.read()
            ix, iy = -1, -1
            if len(points) > 0:
                ix = width - points[0].x
                iy = height - points[0].y

            if touch_flag == 1:
                # --- 界面 1 逻辑 ---
                img.clear()  # 界面 1 有这一步，所以它是干净的

                if ix != -1:
                    check_clear_button(ix, iy)
                    chess_choose(ix, iy)
                    chesscolor_choose(ix, iy)
                    check_chessborad(ix, iy)
                    chess_delete(ix, iy)
                    ui_change(ix, iy)

                redraw_existing_chess()
                draw_clear_button()
                draw_chessborad()
                draw_button()

                img_rotated = img.rotation_corr(z_rotation=180)
                Display.show_image(img_rotated)

            elif touch_flag == 2:
                # 1. 先清空背景（刷白漆）
                img_threshold.draw_rectangle(0, 0, width, height, color=(255, 255, 255), fill=True)

                # 2. 绘制按钮和文字标签
                button_threshold()

                # 3. 处理当前摄像头的图像（二值化/阈值过滤）
                # 注意：这里我们克隆一份画面进行处理，不破坏原图
                img_show = img_cam.copy()

                # 如果你想在屏幕上看到“调节阈值后”的黑白效果，取消下面代码的注释：
                img_show.binary([[i - 128 for i in threshold_current]])

                # 4. 将处理后的摄像头画面“投射”到 UI 画布的中央
                # 这样它就会覆盖在白色背景之上，且不会遮挡两边的按钮（因为按钮在两侧）
                img_threshold.draw_image(img_show, (width - img_show.width()) // 2, (height - img_show.height()) // 2)

                # 5. 处理触摸逻辑
                if ix != -1:
                    key_choose(ix, iy)

                # 6. 旋转并显示
                img_threshold_rotated = img_threshold.rotation_corr(z_rotation=180)
                Display.show_image(img_threshold_rotated)

            points = tp.read()
            if len(points) > 0:
                touch_counter += 1
                if touch_counter > 20:
                    flag = 2
#                print(points[0].x)
            else:
                touch_counter -= 2
                touch_counter = max(0, touch_counter)

            img_cam.compressed_for_ide()  # 压缩图像
            time.sleep_ms(1)


except KeyboardInterrupt as e:
    print(f"user stop")
except BaseException as e:
    print(f"Exception '{e}'")
finally:
    # 销毁 display
    Display.deinit()

    os.exitpoint(os.EXITPOINT_ENABLE_SLEEP)
    time.sleep_ms(100)

    # 释放媒体缓冲区
    MediaManager.deinit()
