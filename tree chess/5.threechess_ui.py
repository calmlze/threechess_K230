import time, os, gc, sys, urandom

from media.display import *
from media.media import *
from machine import TOUCH

try:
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

    fps = time.clock()
    # 创建绘制的图像
    img = image.Image(width, height, image.RGB565)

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

    touch_flag = 1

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
            print("Delete done.")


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

        img.draw_rectangle(800-120, 240, 120, 80, color=(125, 100, 180), thickness=2, fill=True)
        # 360 + 25 = 385
        img.draw_string_advanced(685, 260, 30, "chess", color=(255, 255, 255), scale=2)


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
        img.draw_string_advanced (clear_button_area[0] + 10, clear_button_area[1] + 10,30, "清除", color=(255, 255, 255), scale=2)

    def check_clear_button(x, y):
        global chess_status
        if clear_button_area[0] <= x <= clear_button_area[0]+clear_button_area[2] and \
           clear_button_area[1] <= y <= clear_button_area[1]+clear_button_area[3]:
            img.clear()
            # 重置所有格子状态为 0
            for i in range(9):
                chess_status[i] = 0
############################################################################################################################################################################
    square_size = 90
    left_x_start = 175
    right_x_start = 800 - left_x_start - square_size # 对称计算得出 535
    y_offset = 6  # 顶端留白，使正方形在垂直方向更均衡
    spacing = 96  # 每个区域的高度 (480/5)
    # 左侧方格 (1-5) 从上往下
    # 计算公式: y = i * 96 + 6
    chessblack_one   = (left_x_start, 6, 90, 90)   # 0*96 + 6
    chessblack_two   = (left_x_start, 102, 90, 90) # 1*96 + 6
    chessblack_three = (left_x_start, 198, 90, 90) # 2*96 + 6
    chessblack_four  = (left_x_start, 294, 90, 90) # 3*96 + 6
    chessblack_five  = (left_x_start, 390, 90, 90) # 4*96 + 6

    # 右侧方格 (6-10) 从上往下
    chesswhite_six   = (right_x_start, 6, 90, 90)
    chesswhite_seven = (right_x_start, 102, 90, 90)
    chesswhite_eight = (right_x_start, 198, 90, 90)
    chesswhite_nine  = (right_x_start, 294, 90, 90)
    chesswhite_ten   = (right_x_start, 390, 90, 90)

    # 修改为支持 10 个格子
    chesschoose_status = [1] * 10  # 假设初始状态下这10个格子里都有棋子（左5灰，右5白）
    choose_num = []          # 存储被选中（显示橙色轮廓）的索引

    touch_pressed = False  # 记录手指是否正按在屏幕上


    def check_chess_button(x, y):
        global touch_flag
        if 800-120 <= x <= 800 and 240 <= y <= 320:
            touch_flag = 3

    def check_return_button(x, y):
        global touch_flag
        if 0 <= x <= 120 and 0 <= y <= 100:
            touch_flag = 1


    def draw_of_chess():
        img_chess.draw_rectangle(0, 0, 120, 80, color=(255, 255, 255), thickness=2, fill=True)
        img_chess.draw_string_advanced(25, 25, 30, "return", color=(0, 0, 0), scale=2)

        img_chess.draw_rectangle(0, 120, 120, 80, color=(0, 180, 0), thickness=2, fill=True)
        img_chess.draw_string_advanced(25, 145, 30, "YES", color=(255, 255, 255), scale=2)

        img_chess.draw_rectangle(0, 240, 120, 80, color=(222, 127, 55), thickness=2, fill=True)
        img_chess.draw_string_advanced(15, 265, 30, "reset", color=(255, 255, 255), scale=2)

        for i in range(5):
            # 计算当前行正方形的顶端 Y 坐标
            curr_y = i * spacing + y_offset
            img_chess.draw_rectangle(left_x_start, curr_y, square_size, square_size, color=(255, 255, 255))
            img_chess.draw_circle(left_x_start + 45, curr_y + 45, 35, color=(125, 125, 125), fill=True)

            img_chess.draw_rectangle(right_x_start, curr_y, square_size, square_size, color=(255, 255, 255))
            img_chess.draw_circle(right_x_start + 45, curr_y + 45, 35, color=(255, 255, 255), fill=True)


    # 10个格子的区域列表
    areas_10 = [
        chessblack_one, chessblack_two, chessblack_three, chessblack_four, chessblack_five,
        chesswhite_six, chesswhite_seven, chesswhite_eight, chesswhite_nine, chesswhite_ten
    ]

    def check_chess_touch(x, y):
        global choose_num
        # 遍历 10 个方格区域
        for index, area in enumerate(areas_10):
            # area 格式为 (x, y, w, h)
            if area[0] <= x <= area[0] + area[2] and area[1] <= y <= area[1] + area[3]:
                # 如果当前索引不在选中列表中
                if index not in choose_num:
                    choose_num.append(index) # 点击则加入选中列表
                    # 打印按键的序号 (索引从0开始，所以序号是 index + 1)
                    # 当按下右边第三个(索引7)时，会打印 8
                    print(f"{index + 1}")

                else:
                    choose_num.remove(index) # 再次点击取消选中
                    print(f"取消选择: {index + 1}")


                # 如果你想看完整的当前选中列表，可以保留下面这行
                # print(f"当前选中列表: {choose_num}")
                break

    def draw_chess_with_outline():
        # 绘制基础界面
        draw_of_chess()

        # 在基础界面上叠加橙色轮廓
        for index in choose_num:
            area = areas_10[index]
            # 计算圆心：x + 45, y + 45 (因为 square_size 是 90)
            c_x, c_y = area[0] + 45, area[1] + 45
            # 绘制橙色轮廓 (半径 40 略大于棋子半径 35)
            img_chess.draw_circle(c_x, c_y, 38, color=(222, 127, 55), thickness=4, fill=False)



    img_chess = image.Image(width, height, image.RGB565)
    while True:
            fps.tick()
            os.exitpoint()

            img.clear()

            if touch_flag == 3:
                redraw_existing_chess()
                p = tp.read(1)
                if p != ():
                    for idx, point in enumerate(p, start=1):
                        inverted_x = width - point.x
                        inverted_y = height - point.y

                        check_clear_button(inverted_x, inverted_y)
                        chess_choose(inverted_x, inverted_y)
                        chesscolor_choose(inverted_x, inverted_y)
                        check_chessborad(inverted_x, inverted_y)
                        chess_delete(inverted_x, inverted_y)
                        check_chess_button(inverted_x, inverted_y)

                draw_clear_button()
                draw_chessborad()
                draw_button()
                img_rotated = img.rotation_corr(z_rotation=180)
                Display.show_image(img_rotated)

            elif touch_flag == 1:
                img_chess.clear()
                p = tp.read(1)

                if p != ():  # 如果当前有触摸点
                    if not touch_pressed:  # 只有在上一次是“未按下”状态时才处理逻辑
                        # 记录第一触摸点
                        point = p[0]
                        inverted_x = width - point.x
                        inverted_y = height - point.y

                        # 执行逻辑
                        check_return_button(inverted_x, inverted_y)
                        check_chess_touch(inverted_x, inverted_y)

                        touch_pressed = True  # 加锁，防止本次触摸重复触发
                else:
                    touch_pressed = False  # 手指抬起了，解锁


                draw_of_chess()
                draw_chess_with_outline()
                img_rotated = img_chess.rotation_corr(z_rotation=180)
                Display.show_image(img_rotated)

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
