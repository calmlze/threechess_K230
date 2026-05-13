import time, os, gc, sys, urandom
from media.sensor import *
from media.display import *
from media.media import *
from machine import UART
from machine import FPIOA,Timer
import math
from machine import TOUCH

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
width = DISPLAY_WIDTH
height = DISPLAY_HEIGHT

board = [[2 for _ in range(3)] for _ in range(3)]  # 3x3 棋盘状态初始化
board_save = [[2 for _ in range(3)] for _ in range(3)]  # 3x3 棋盘状态初始化
board_xy = [[(0, 0) for _ in range(3)] for _ in range(3)]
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


clear_button_area = (width - 100, 0, 100, 50)  # 清除按钮区域（右上角）
# 实例化 TOUCH 设备 0
tp = TOUCH(0)
last_point = None  # 记录上一个触摸点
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
current_pre_color = None # 记录当前准备放置的颜色 (white 或 black)
delete_num = [] # 专门记录当前哪些格子被画了橙色轮廓
MISS_THRESHOLD = 4
chess_counters = [0] * 9
PIECE_HOLD_MS = 4000 # 棋子短暂丢识别时的保持时间(ms)
chess_last_seen_ms = [0] * 9 # 每个格子最后一次识别到棋子的时间戳(ms)
CELL_SAMPLE_HALF = 12 # 颜色采样ROI半径(像素)，越大越稳但越慢
CELL_SAMPLE_STEP = 3 # 颜色采样步长(像素)，越小越准但越慢
BLACK_LUMA_TH = 70 # 黑子像素亮度阈值(越大越容易判黑，受光照影响大)
WHITE_LUMA_TH = 170 # 白子像素亮度阈值(越小越容易判白，受光照影响大)
BLACK_CENTER_LUMA_TH = 120 # 黑子中心亮度阈值(中心越暗越像黑子)
WHITE_CENTER_LUMA_TH = 160 # 白子中心亮度阈值(中心越亮越像白子)
BW_MARGIN_PCT = 12 # 黑白占比差值保护(%)，避免顶部高光把黑子判成白子
BLACK_RATIO_WEAK = 35 # 黑像素占比弱阈值(%)，用于缓慢累积置信度
BLACK_RATIO_STRONG = 50 # 黑像素占比强阈值(%)，用于快速累积置信度
WHITE_RATIO_WEAK = 35 # 白像素占比弱阈值(%)，用于缓慢累积置信度
WHITE_RATIO_STRONG = 50 # 白像素占比强阈值(%)，用于快速累积置信度
CELL_SCORE_MAX = 12 # 单格颜色置信度最大值
CELL_SCORE_ON = 6 # 单格判定为“有棋子”的置信度阈值
CELL_SCORE_KEEP = 3 # 单格维持“仍有棋子”的最低置信度
MIN_CIRCLE_R = 4 # 圆检测最小半径(像素)，过滤噪声
MAX_CIRCLE_R = 22 # 圆检测最大半径(像素)，避免把大圆/边框当棋子
cell_black_score = [0] * 9 # 每格黑子置信度(用于时间滤波，提升稳定性)
cell_white_score = [0] * 9 # 每格白子置信度(用于时间滤波，提升稳定性)

touch_counter = 0
touch_flag = 1
button_color = (150, 150, 150)
text_color = (0, 0, 0)
threshold = [40, 51, 15, 55, 1, 40]
threshold_current = [0, 255, 0, 255, 0, 255]
msg_timeout = 0
show_msg = ""

left_x_start = 175
right_x_start = 535
square_size = 90
y_offset = 6  # 顶端留白，使正方形在垂直方向更均衡
spacing = 96  # 每个区域的高度 (480/5)
# 左侧方格 (1-5) 从上往下
# 计算公式: y = i * 96 + 6
chessblack_one   = (175, 6, 90, 90)   # 0*96 + 6
chessblack_two   = (175, 102, 90, 90) # 1*96 + 6
chessblack_three = (175, 198, 90, 90) # 2*96 + 6
chessblack_four  = (175, 294, 90, 90) # 3*96 + 6
chessblack_five  = (175, 390, 90, 90) # 4*96 + 6

# 右侧方格 (6-10) 从上往下
chesswhite_six   = (535, 6, 90, 90)
chesswhite_seven = (535, 102, 90, 90)
chesswhite_eight = (535, 198, 90, 90)
chesswhite_nine  = (535, 294, 90, 90)
chesswhite_ten   = (535, 390, 90, 90)

choose_list = []
touch_pressed = False

chessnum = 0
chess_removed_status = [0] * 10

mode_flag = 1

next_chess = 0 #下一步棋子下在什么位置
run_flag = 0 #装置执棋，0为黑，1为白
play_flag = 1 #玩家标志位
machine_flag = 1 #三子棋装置标志位

# 模式4下的专用全局变量
ai_moved = False # 装置是否已动作
player_last_count = 0 # 记录棋盘上棋子总数
mode4_hint_cell = (-1, -1) # 模式4：AI下一步提示格子(行,列)
mode4_hint_active = False # 模式4：是否在LCD上显示下一步轮廓
mode4_cmd_sent = False # 模式4：是否已发送一次AI落子指令(等待识别到AI棋子后再允许下一次)
mode4_waiting_ok = False # 模式4：是否正在等待下位机OK回执(OK_flag==NO时应停止图像检测)
mode4_board_before = None # 模式4：落子前棋盘快照(3x3)
mode4_board_after = None # 模式4：落子后棋盘快照(3x3)
mode4_move_history = [] # 模式4：走子记录列表[(before, after, piece_num, target_idx, kind)]
mode4_pending_active = False # 模式4：是否存在pending落子(已发指令未确认)
mode4_pending_kind = "" # 模式4：pending类型("manual"/"ai")
mode4_pending_piece_num = 0 # 模式4：pending棋子序号(1-10)
mode4_pending_target = 0 # 模式4：pending棋盘位置(11-19)
mode4_pending_r = -1 # 模式4：pending行(0-2)
mode4_pending_c = -1 # 模式4：pending列(0-2)
mode4_pending_color = 2 # 模式4：pending颜色(0黑/1白/2空)
MODE4_CONFIRM_MS = 900 # 模式4：确认“棋子已稳定落在该格”的最小停留时间(ms)
mode4_waiting_confirm = False # 模式4：OK后进入确认阶段，需稳定识别后才算落子成功
mode4_confirm_start_ms = 0 # 模式4：确认阶段起始时间戳(ms)
mode4_player_base_board = None # 模式4：玩家回合的基线棋盘(用于检测新增棋子)
mode4_player_candidate_active = False # 模式4：玩家落子候选是否存在
mode4_player_candidate_start_ms = 0 # 模式4：玩家落子候选开始时间戳(ms)
mode4_player_candidate_cells = [] # 模式4：玩家新增棋子候选格子列表[(r,c)]

OK_flag = 'OK'

BOARD_MOVE_CONFIRM_MS = 500 # 棋盘移位确认时间(ms)：变化持续超过该时间才上报
board_move_candidate_sig = None # 棋盘移位候选签名(用于去抖/稳定确认)
board_move_candidate_start_ms = 0 # 棋盘移位候选开始时间戳(ms)
board_move_last_report_sig = None # 上一次已上报的移位签名(避免重复上报)
board_move_last_report_ms = 0 # 上一次移位上报的时间戳(ms)

###########################################  人机博弈  ###################################################
# --- 人机博弈模式4封装逻辑 ---

def get_chess_winner(b):
    """检查棋盘状态：0黑胜, 1白胜, 3平局, None继续"""
    for i in range(3):
        if b[i][0] == b[i][1] == b[i][2] and b[i][0] != 2: return b[i][0]
        if b[0][i] == b[1][i] == b[2][i] and b[0][i] != 2: return b[0][i]
    if b[0][0] == b[1][1] == b[2][2] and b[0][0] != 2: return b[0][0]
    if b[0][2] == b[1][1] == b[2][0] and b[0][2] != 2: return b[0][2]
    if all(cell != 2 for row in b for cell in row): return 3
    return None

def minimax(b, depth, is_maximizing, ai_color):
    player_color = 1 if ai_color == 0 else 0
    res = get_chess_winner(b)
    if res == ai_color: return 10 - depth
    if res == player_color: return depth - 10
    if res == 3: return 0
    if is_maximizing:
        best_score = -1000
        for i in range(3):
            for j in range(3):
                if b[i][j] == 2:
                    b[i][j] = ai_color
                    score = minimax(b, depth + 1, False, ai_color)
                    b[i][j] = 2
                    best_score = max(score, best_score)
        return best_score
    else:
        best_score = 1000
        for i in range(3):
            for j in range(3):
                if b[i][j] == 2:
                    b[i][j] = player_color
                    score = minimax(b, depth + 1, True, ai_color)
                    b[i][j] = 2
                    best_score = min(score, best_score)
        return best_score

def get_best_move(b, ai_color):
    best_score = -1000
    move = (-1, -1)
    for i in range(3):
        for j in range(3):
            if b[i][j] == 2:
                b[i][j] = ai_color
                score = minimax(b, 0, False, ai_color)
                b[i][j] = 2
                if score > best_score:
                    best_score = score
                    move = (i, j)
    return move

def show_end_popup(img, msg):
    """LCD 胜负结果弹窗"""
    img.draw_rectangle(150, 180, 500, 120, color=(200, 200, 200), fill=True)
    img.draw_rectangle(150, 180, 500, 120, color=(0, 0, 0), thickness=3)
    img.draw_string_advanced(170, 225, 30, msg, color=(255, 0, 0))
    # 立即推送显示
    tmp = img.rotation_corr(z_rotation=180)
    Display.show_image(tmp)
    time.sleep(5)

# 模式4 内部状态变量
ai_moved_flag = False

def _mode4_pick_piece_num():
    global chessnum, chess_removed_status, choose_list, current_pre_color, run_flag

    device_is_white = (run_flag == 1) # 装置执棋颜色：True白 / False黑
    min_num = 6 if device_is_white else 1 # 可抓取棋子序号下界(含)
    max_num = 10 if device_is_white else 5 # 可抓取棋子序号上界(含)

    if chessnum and (min_num <= chessnum <= max_num) and chess_removed_status[chessnum - 1] == 0:
        choose_list = [chessnum - 1] # 同步touch_flag=3界面的高亮
        current_pre_color = chesswhite if device_is_white else chessblack # 同步预选颜色
        return chessnum

    for n in range(min_num, max_num + 1):
        if chess_removed_status[n - 1] == 0:
            chessnum = n
            choose_list = [n - 1] # 同步touch_flag=3界面的高亮
            current_pre_color = chesswhite if device_is_white else chessblack # 同步预选颜色
            return n

    return 0


def handle_mode4_logic():
    global run_flag, play_flag, board, mode_flag, ai_moved_flag, next_chess
    global player_last_count, mode4_hint_cell, mode4_hint_active, mode4_cmd_sent, OK_flag, board_save
    global mode4_waiting_ok, mode4_board_before, mode4_board_after, mode4_move_history
    global mode4_pending_active, mode4_pending_kind, mode4_pending_piece_num, mode4_pending_target
    global mode4_pending_r, mode4_pending_c, mode4_pending_color
    global mode4_waiting_confirm, mode4_confirm_start_ms
    global mode4_player_base_board, mode4_player_candidate_active, mode4_player_candidate_start_ms, mode4_player_candidate_cells
    global chessnum, chess_removed_status, choose_list, current_pre_color

    if OK_flag != 'OK' or mode4_waiting_ok or mode4_waiting_confirm:
        return

    # 1. 自动先手判断 (识别到棋盘有黑子且装置未曾动作)
    current_pieces = sum(1 for row in board for cell in row if cell != 2)
    if mode4_player_base_board is None:
        mode4_player_base_board = [row[:] for row in board]
        player_last_count = current_pieces
    if not ai_moved_flag and current_pieces == 1:
        # 查找玩家落下的第一颗棋子
        for r in range(3):
            for c in range(3):
                if board[r][c] == 0: # 玩家先手黑子
                    run_flag = 1    # 装置后手执白
                    play_flag = 0   # 轮到装置思考
                    ai_moved_flag = True
                    player_last_count = current_pieces # 玩家已落子数量(用于触发AI只在玩家落子后提示)
                    mode4_hint_active = False # 清空上一局提示
                    mode4_cmd_sent = False # 允许发送AI指令
                    print("Player First: Device set to WHITE")

    # 1.1 玩家落子检测：需要在同一格稳定停留一段时间后才确认(防止瞬间误检触发装置自走)
    if play_flag == 1 and (not mode4_cmd_sent) and current_pieces > player_last_count:
        base_board = mode4_player_base_board if mode4_player_base_board is not None else [[2 for _ in range(3)] for _ in range(3)]
        new_cells = []
        for r in range(3):
            for c in range(3):
                if base_board[r][c] == 2 and board[r][c] != 2:
                    new_cells.append((r, c))

        if new_cells:
            now_ms = time.ticks_ms()
            if (not mode4_player_candidate_active) or (new_cells != mode4_player_candidate_cells):
                mode4_player_candidate_active = True
                mode4_player_candidate_start_ms = now_ms
                mode4_player_candidate_cells = new_cells
            elif time.ticks_diff(now_ms, mode4_player_candidate_start_ms) >= MODE4_CONFIRM_MS:
                player_last_count = current_pieces
                mode4_player_base_board = [row[:] for row in board]
                mode4_player_candidate_active = False
                mode4_player_candidate_start_ms = 0
                mode4_player_candidate_cells = []
                play_flag = 0
                mode4_hint_active = False
                mode4_cmd_sent = False
    else:
        mode4_player_candidate_active = False
        mode4_player_candidate_start_ms = 0
        mode4_player_candidate_cells = []

    # 2. 装置博弈回合
    if play_flag == 0 and (not mode4_cmd_sent) and OK_flag == 'OK':
        ai_color = 0 if run_flag == 0 else 1
        move_r, move_c = get_best_move(board, ai_color)
        if move_r != -1:
            next_chess = move_r * 3 + move_c
            piece_num = _mode4_pick_piece_num() # 本回合装置需要抓取的棋子序号(与touch_flag=3一致)
            if piece_num == 0:
                print("Mode4: no available piece to pick")
                return

            mode4_board_before = [row[:] for row in board] # 装置落子前棋盘快照
            mode4_board_after = [row[:] for row in board] # 装置落子后棋盘快照
            if mode4_board_after[move_r][move_c] == 2:
                mode4_board_after[move_r][move_c] = ai_color

            uart.write(f"(4,{piece_num},{next_chess+11})".encode()) # 模式4模板：(4,棋子序号,落棋位置)
            print(f"(4,{piece_num},{next_chess+11})")

            choose_list = [] # 清空高亮
            chessnum = 0 # 清空当前选择的棋子序号
            board_save = [row[:] for row in board]
            OK_flag = 'NO'
            mode4_waiting_ok = True

            mode4_pending_active = True
            mode4_pending_kind = "ai"
            mode4_pending_piece_num = piece_num
            mode4_pending_target = next_chess + 11
            mode4_pending_r = move_r
            mode4_pending_c = move_c
            mode4_pending_color = ai_color


            mode4_hint_cell = (move_r, move_c) # 记录AI下一步提示格子
            mode4_hint_active = True # 玩家落子后才显示提示
            mode4_cmd_sent = True # 防止同一回合重复发送

            play_flag = 1
            ai_moved_flag = True

    # 3. 轮廓关闭与回合切换交给 OK+稳定确认阶段处理，避免误检导致状态跳变

    # 4. 胜负判断
    winner = get_chess_winner(board)

    if winner is not None:
        ai_color = 0 if run_flag == 0 else 1
        if winner == ai_color:
            show_end_popup(img_lcd, "超时空巴别塔是最强的，小伙子还要练")
        elif winner == 3:
            show_end_popup(img_lcd, "旗鼓相当，不分伯仲")

        # 重置模式，回到主菜单
        mode_flag = 1
        ai_moved_flag = False
        player_last_count = 0
        mode4_hint_cell = (-1, -1)
        mode4_hint_active = False
        mode4_cmd_sent = False
        # 重置棋盘状态
        for i in range(9): chess_status[i] = 0
        board = [[2 for _ in range(3)] for _ in range(3)]
        board_save = [[2 for _ in range(3)] for _ in range(3)]  # 3x3 棋盘状态初始化

def draw_mode4_hint():
    global mode4_hint_cell, mode4_hint_active
    if not mode4_hint_active:
        return
    hint_r, hint_c = mode4_hint_cell # AI提示格子(行,列)
    if hint_r == -1:
        return
    areas = [
        chessarea_one, chessarea_two, chessarea_three,
        chessarea_four, chessarea_five, chessarea_six,
        chessarea_seven, chessarea_eight, chessarea_nine
    ]
    area = areas[hint_r * 3 + hint_c] # 对应UI格子区域
    cx, cy = area[0] + 75, area[1] + 75 # UI中心点坐标
    img_lcd.draw_circle(cx, cy, 55, color=(0, 255, 0), thickness=5, fill=False)


#########################################  chess choose  ##########################################

def check_chess_button(x, y):
        global touch_flag
        if 800-120 <= x <= 800 and 240 <= y <= 320:
            touch_flag = 3

def check_return_button(x, y):
    global touch_flag,choose_list, chessnum
    if 0 <= x <= 120 and 0 <= y <= 100:
        if chessnum != 0:
            if 1 <= chessnum <= 5:
                current_pre_color = chessblack  # 选了黑棋，返回后必须是黑
            elif 6 <= chessnum <= 10:
                current_pre_color = chesswhite  # 选了白棋，返回后必须是白
            chess_removed_status[chessnum - 1] = 1
            choose_list = []


        touch_flag = 1

def check_reset_button(x, y):
    global chess_removed_status,choose_list, chessnum
    if 0 <= x <= 120 and 240 <= y <= 320:
        for i in range(10):
            if 1 <= chessnum <= 5:
                current_pre_color = chessblack  # 对应界面3左侧黑棋
            elif 6 <= chessnum <= 10:
                current_pre_color = chesswhite  # 对应界面3右侧白棋
            chess_removed_status[i] = 0
            choose_list = []
            chessnum = 0


def draw_of_chess():
    img_chess.draw_rectangle(0, 0, 120, 80, color=(255, 255, 255), thickness=2, fill=True)
    img_chess.draw_string_advanced(25, 25, 30, "return", color=(0, 0, 0), scale=2)

    img_chess.draw_rectangle(0, 240, 120, 80, color=(222, 127, 55), thickness=2, fill=True)
    img_chess.draw_string_advanced(15, 265, 30, "reset", color=(255, 255, 255), scale=2)

    for i in range(5):
        curr_y = i * spacing + y_offset

        # --- 左侧黑子处理 ---
        img_chess.draw_rectangle(left_x_start, curr_y, square_size, square_size, color=(255, 255, 255))
        # 判断：如果没被点掉，画灰色；如果点掉了，画纯黑
        l_color = (125, 125, 125) if chess_removed_status[i] == 0 else (0, 0, 0)
        img_chess.draw_circle(left_x_start + 45, curr_y + 45, 35, color=l_color, fill=True)

        # --- 右侧白子处理 ---
        img_chess.draw_rectangle(right_x_start, curr_y, square_size, square_size, color=(255, 255, 255))
        # 判断：如果没被点掉，画白色；如果点掉了，画纯黑
        r_color = (255, 255, 255) if chess_removed_status[i+5] == 0 else (0, 0, 0)
        img_chess.draw_circle(right_x_start + 45, curr_y + 45, 35, color=r_color, fill=True)


# 10个格子的区域列表
areas_10 = [
    chessblack_one, chessblack_two, chessblack_three, chessblack_four, chessblack_five,
    chesswhite_six, chesswhite_seven, chesswhite_eight, chesswhite_nine, chesswhite_ten
]

def check_chess_touch(x, y):
    global choose_list, chessnum, current_pre_color
    for index, area in enumerate(areas_10):
        if area[0] <= x <= area[0] + area[2] and area[1] <= y <= area[1] + area[3]:
            if index in choose_list:
                choose_list = []
                chessnum = 0
            else:
                choose_list = [index]
                chessnum = index + 1

                if index < 5:
                    current_pre_color = chessblack # 选中 1-5 号，同步为黑棋
                else:
                    current_pre_color = chesswhite # 选中 6-10 号，同步为白棋
            break

def draw_chess_with_outline():
    # 绘制基础界面
    draw_of_chess()

    # 在基础界面上叠加橙色轮廓
    for index in choose_list:
        area = areas_10[index]
        # 计算圆心：x + 45, y + 45 (因为 square_size 是 90)
        c_x, c_y = area[0] + 45, area[1] + 45
        # 绘制橙色轮廓 (半径 40 略大于棋子半径 35)
        img_chess.draw_circle(c_x, c_y, 38, color=(222, 127, 55), thickness=4, fill=False)

#####################################       图像识别处理    #######################################


def _order_quad_points(points):
    pts = [(int(p[0]), int(p[1])) for p in points]  # 四个角点(像素坐标)
    sums = [p[0] + p[1] for p in pts]  # x+y：用于定位左上/右下
    diffs = [p[0] - p[1] for p in pts]  # x-y：用于定位右上/左下

    tl = pts[sums.index(min(sums))]  # 左上角点
    br = pts[sums.index(max(sums))]  # 右下角点
    tr = pts[diffs.index(max(diffs))]  # 右上角点
    bl = pts[diffs.index(min(diffs))]  # 左下角点
    return tl, tr, bl, br


def _select_best_rect(rects, last_center):
    best_rect = None
    best_score = None

    last_cx, last_cy = last_center  # 上一帧矩形中心(用于连续跟踪)
    for rect in rects:
        w = rect.w()  # 矩形宽(像素)
        h = rect.h()  # 矩形高(像素)
        if w <= 0 or h <= 0:
            continue

        area = w * h  # 矩形面积(用于优先选择更稳定的大目标)
        perimeter = 2 * (w + h)  # 矩形周长(用于粗过滤)
        if perimeter < 200 or perimeter > 2000:
            continue

        long_side = w if w > h else h  # 长边(像素)
        short_side = h if w > h else w  # 短边(像素)
        aspect_permille = long_side * 1000 // short_side  # 纵横比(千分比，1000≈正方形)
        if aspect_permille > 2800:
            continue

        cx = rect.x() + w // 2  # 当前矩形中心x
        cy = rect.y() + h // 2  # 当前矩形中心y

        if last_cx != 0 or last_cy != 0:
            dx = cx - last_cx  # 与上一帧中心的x偏移
            dy = cy - last_cy  # 与上一帧中心的y偏移
            dist2 = dx * dx + dy * dy  # 距离平方(越小越连续)
            score = area * 5 - dist2  # 评分：大且连续优先
        else:
            aspect_penalty = (aspect_permille - 1000) if aspect_permille > 1000 else 0  # 偏离正方形的惩罚
            score = area * 5 - aspect_penalty * 50  # 评分：大且近似正方形优先

        if best_score is None or score > best_score:
            best_score = score
            best_rect = rect

    return best_rect


def _rgb565_to_rgb(pix565):
    r5 = (pix565 >> 11) & 0x1F # 红色5bit
    g6 = (pix565 >> 5) & 0x3F # 绿色6bit
    b5 = pix565 & 0x1F # 蓝色5bit
    r = r5 * 255 // 31 # 红色8bit
    g = g6 * 255 // 63 # 绿色8bit
    b = b5 * 255 // 31 # 蓝色8bit
    return (r, g, b)


def _get_rgb(img, x, y):
    pix = img.get_pixel(int(x), int(y)) # 获取像素
    if isinstance(pix, int):
        return _rgb565_to_rgb(pix)
    return pix


def _luma(rgb):
    return (rgb[0] * 30 + rgb[1] * 59 + rgb[2] * 11) // 100 # 亮度估计(0-255)


def _sample_black_white_ratio(img, center_x, center_y):
    img_w = img.width() # 图像宽(像素)
    img_h = img.height() # 图像高(像素)

    cx = int(center_x) # 中心x
    cy = int(center_y) # 中心y

    total_cnt = 0 # 采样点总数
    black_cnt = 0 # 黑像素数量
    white_cnt = 0 # 白像素数量
    center_cnt = 0 # 中心采样点数量
    center_luma_sum = 0 # 中心亮度和

    half = CELL_SAMPLE_HALF # ROI半径
    step = CELL_SAMPLE_STEP # ROI步长

    x0 = cx - half # ROI左边界
    y0 = cy - half # ROI上边界
    x1 = cx + half # ROI右边界
    y1 = cy + half # ROI下边界

    if x0 < 0: x0 = 0
    if y0 < 0: y0 = 0
    if x1 >= img_w: x1 = img_w - 1
    if y1 >= img_h: y1 = img_h - 1

    for yy in range(y0, y1 + 1, step):
        for xx in range(x0, x1 + 1, step):
            rgb = _get_rgb(img, xx, yy) # 采样RGB
            y_luma = _luma(rgb) # 采样亮度
            total_cnt += 1
            if y_luma <= BLACK_LUMA_TH:
                black_cnt += 1
            elif y_luma >= WHITE_LUMA_TH:
                white_cnt += 1
            dx = xx - cx # 相对中心x
            dy = yy - cy # 相对中心y
            if dx * dx + dy * dy <= (half // 2) * (half // 2):
                center_cnt += 1
                center_luma_sum += y_luma

    ring_r1 = half # 外环半径
    ring_r2 = max(half // 2, 2) # 内环半径
    for deg in range(0, 360, 30):
        ang = deg * math.pi / 180.0 # 角度转弧度
        for rr in (ring_r2, ring_r1):
            sx = cx + int(rr * math.cos(ang)) # 环采样点x
            sy = cy + int(rr * math.sin(ang)) # 环采样点y
            if sx < 0 or sy < 0 or sx >= img_w or sy >= img_h:
                continue
            rgb = _get_rgb(img, sx, sy) # 采样RGB
            y_luma = _luma(rgb) # 采样亮度
            total_cnt += 1
            if y_luma <= BLACK_LUMA_TH:
                black_cnt += 1
            elif y_luma >= WHITE_LUMA_TH:
                white_cnt += 1

    if total_cnt == 0:
        return (0, 0, 0, 0)

    black_pct = black_cnt * 100 // total_cnt # 黑像素占比(%)
    white_pct = white_cnt * 100 // total_cnt # 白像素占比(%)
    center_luma = (center_luma_sum // center_cnt) if center_cnt > 0 else 0 # 中心平均亮度
    return (black_pct, white_pct, total_cnt, center_luma)


def _detect_piece_color_by_sampling(img, center_x, center_y):
    black_pct, white_pct, total_cnt, center_luma = _sample_black_white_ratio(img, center_x, center_y) # 获取黑/白占比与中心亮度
    if total_cnt == 0:
        return None
    if center_luma != 0:
        if center_luma <= BLACK_CENTER_LUMA_TH:
            return 0
        if center_luma >= WHITE_CENTER_LUMA_TH:
            return 1
    if black_pct >= BLACK_RATIO_STRONG and black_pct >= white_pct + BW_MARGIN_PCT:
        return 0
    if white_pct >= WHITE_RATIO_STRONG and white_pct >= black_pct + BW_MARGIN_PCT:
        return 1
    return None


def _update_piece_detection_by_cells(img):
    global chess_status, chess_last_seen_ms, cell_black_score, cell_white_score
    global mode_flag, mode4_waiting_ok, mode4_waiting_confirm, mode4_pending_active

    if board_xy[0][0][0] == 0 and board_xy[0][0][1] == 0:
        return

    now_ms = time.ticks_ms() # 当前时间戳(ms)
    for rr in range(3):
        for cc in range(3):
            idx = rr * 3 + cc # 该格子索引(0-8)
            cell_cx, cell_cy = board_xy[rr][cc] # 该格子中心(摄像头坐标)
            if cell_cx == 0 and cell_cy == 0:
                continue

            black_pct, white_pct, total_cnt, center_luma = _sample_black_white_ratio(img, cell_cx, cell_cy) # 该格子的黑/白占比与中心亮度
            if total_cnt == 0:
                continue

            if black_pct >= BLACK_RATIO_STRONG:
                cell_black_score[idx] = min(CELL_SCORE_MAX, cell_black_score[idx] + 2)
            elif black_pct >= BLACK_RATIO_WEAK:
                cell_black_score[idx] = min(CELL_SCORE_MAX, cell_black_score[idx] + 1)
            else:
                cell_black_score[idx] = max(0, cell_black_score[idx] - 1)

            if white_pct >= WHITE_RATIO_STRONG:
                cell_white_score[idx] = min(CELL_SCORE_MAX, cell_white_score[idx] + 2)
            elif white_pct >= WHITE_RATIO_WEAK:
                cell_white_score[idx] = min(CELL_SCORE_MAX, cell_white_score[idx] + 1)
            else:
                cell_white_score[idx] = max(0, cell_white_score[idx] - 1)

            if chess_status[idx] == 0:
                if mode_flag == 4 and (mode4_waiting_ok or mode4_waiting_confirm or mode4_pending_active):
                    continue
                if cell_black_score[idx] >= CELL_SCORE_ON and cell_black_score[idx] >= cell_white_score[idx] + 2:
                    chessboard(0, cell_cx, cell_cy, board_xy)
                elif cell_white_score[idx] >= CELL_SCORE_ON and cell_white_score[idx] >= cell_black_score[idx] + 2:
                    chessboard(1, cell_cx, cell_cy, board_xy)
            elif chess_status[idx] == 2:
                if cell_black_score[idx] >= CELL_SCORE_KEEP:
                    chess_last_seen_ms[idx] = now_ms
            elif chess_status[idx] == 1:
                if cell_white_score[idx] >= CELL_SCORE_KEEP:
                    chess_last_seen_ms[idx] = now_ms


def blob_xy():
    global cx_5,cy_5,flag_time,flag_blob,time_blob,line_x0,line_x1,line_y0,line_y1,cy_rect,cx_rect

    img_w = img_cam.width()
    img_h = img_cam.height()

    blobs = img_cam.find_blobs(color_threshold,roi=(110,50,40,40),area_threshold=500, pixels_threshold=200, margin=False)
    if blobs:
        if flag_time:
            time_blob = time.ticks_ms()
            flag_time = False
        for blob in blobs:
            cx_5 = blob.x() + blob.w() // 2  # 色块中心坐标
            cy_5 = blob.y() + blob.h() // 2
#            corner = blob.corners()
#            img_cam.draw_line(corner[0][0],corner[0][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
#            img_cam.draw_line(corner[2][0],corner[2][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
#            img_cam.draw_line(corner[2][0],corner[2][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
#            img_cam.draw_line(corner[0][0],corner[0][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
            img_cam.draw_rectangle(blob.rect())
            if time.ticks_ms() - time_blob > 3000:
                flag_blob = False

    #获取对角线
    rects = img_cam.find_rects(threshold=15000)
    if rects:
        best_rect = _select_best_rect(rects, (cx_rect, cy_rect))  # 选出最稳定的矩形(支持旋转后跟踪)
        if best_rect:
            cx_rect = best_rect.x() + best_rect.w() // 2  # 矩形中心x(用于下一帧连续跟踪)
            cy_rect = best_rect.y() + best_rect.h() // 2  # 矩形中心y(用于下一帧连续跟踪)

            corners_raw = best_rect.corners()  # 原始角点(顺序不固定，旋转后会变化)
            p_tl, p_tr, p_bl, p_br = _order_quad_points(corners_raw)  # 角点重排为：左上/右上/左下/右下

            line_x0 = p_tl[0] / img_w  # 对角线起点x(归一化)
            line_y0 = p_tl[1] / img_h  # 对角线起点y(归一化)
            line_x1 = p_br[0] / img_w  # 对角线终点x(归一化)
            line_y1 = p_br[1] / img_h  # 对角线终点y(归一化)

            img_cam.draw_line(p_tl[0], p_tl[1], p_br[0], p_br[1], color=(0, 255, 255), thickness=3)


def get_cell_center(p1, p2, p3, p4, row, col):
    """
    p1, p2, p3, p4 分别为左上、右上、左下、右下四个顶点的 (x, y)
    row, col 为 0, 1, 2
    """
    p_tl, p_tr, p_bl, p_br = _order_quad_points([p1, p2, p3, p4])  # 兼容角点顺序错乱(棋盘旋转时常见)
    # 计算该行左右边缘的插值点
    # v 是纵向比例：第一行中心在 1/6 处，第二行在 3/6, 第三行在 5/6
    v = (2 * row + 1) / 6.0  # 纵向比例(行中心位置)

    # 左边缘线上的点
    left_x = p_tl[0] + v * (p_bl[0] - p_tl[0])  # 左边缘插值点x
    left_y = p_tl[1] + v * (p_bl[1] - p_tl[1])  # 左边缘插值点y

    # 右边缘线上的点
    right_x = p_tr[0] + v * (p_br[0] - p_tr[0])  # 右边缘插值点x
    right_y = p_tr[1] + v * (p_br[1] - p_tr[1])  # 右边缘插值点y

    # 在左右插值点之间进行横向插值
    # u 是横向比例：1/6, 3/6, 5/6
    u = (2 * col + 1) / 6.0  # 横向比例(列中心位置)

    target_x = left_x + u * (right_x - left_x)  # 目标格子中心x
    target_y = left_y + u * (right_y - left_y)  # 目标格子中心y

    return (int(target_x), int(target_y))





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



def chessboard(color, x, y, board_xy):
    global board, chess_status, chess_counters, chess_last_seen_ms

    # 1. 获取棋盘四个角的边界（基于你计算出的 board_xy）
    # 假设 board_xy[0][0] 是左上, board_xy[2][2] 是右下
    x_min = min(board_xy[0][0][0], board_xy[2][0][0]) - 20 # 适当留一点buffer
    x_max = max(board_xy[0][2][0], board_xy[2][2][0]) + 20
    y_min = min(board_xy[0][0][1], board_xy[0][2][1]) - 20
    y_max = max(board_xy[2][0][1], board_xy[2][2][1]) + 20

    # 2. 如果棋子中心坐标不在这个大矩形内，直接判定为棋盘外，不进行后续距离计算
    if not (x_min <= x <= x_max and y_min <= y <= y_max):
        return

    min_dist = 999999
    target_cell = None

    for i in range(3):
        for j in range(3):
            rx, ry = board_xy[i][j]
            dist = (x - rx)**2 + (y - ry)**2
            if dist < min_dist:
                min_dist = dist
                target_cell = (i, j)

    # 3. 收紧阈值：2500 是 50像素的平方。
    # 如果你的格子中心间距较小，建议改为 1600 (40像素) 或更小
    if target_cell and min_dist < 1600:
        row, col = target_cell
        idx = row * 3 + col

        if color == 1:  # 白色
            chess_counters[idx] = MISS_THRESHOLD
            chess_status[idx] = 1
            board[row][col] = 1
            chess_last_seen_ms[idx] = time.ticks_ms() # 更新该格子最后一次识别到棋子的时间
        elif color == 0: # 黑色
            chess_counters[idx] = MISS_THRESHOLD
            chess_status[idx] = 2
            board[row][col] = 0
            chess_last_seen_ms[idx] = time.ticks_ms() # 更新该格子最后一次识别到棋子的时间
            win_or_lose()

#def board_estimate():


def _check_board_move_when_idle_and_report():
    global board, board_save, board_xy, uart
    global OK_flag, chessnum, current_pre_color, mode_flag
    global mode4_waiting_ok, mode4_waiting_confirm, mode4_pending_active
    global board_move_candidate_sig, board_move_candidate_start_ms
    global board_move_last_report_sig, board_move_last_report_ms

    if OK_flag != 'OK':
        return
    if chessnum != 0 or current_pre_color is not None:
        return
    if mode_flag == 4 and (mode4_waiting_ok or mode4_waiting_confirm or mode4_pending_active):
        return

    if board == board_save:
        board_move_candidate_sig = None
        board_move_candidate_start_ms = 0
        return

    old_piece_count = sum(1 for row in board_save for cell in row if cell != 2) # 原棋盘棋子数量
    new_piece_count = sum(1 for row in board for cell in row if cell != 2) # 新棋盘棋子数量
    if old_piece_count != new_piece_count:
        return

    diff_list = [] # 变化格子列表[(格子序号1-9, 旧值, 新值)]
    src_candidates = [] # 原位置候选[(r,c,旧值)]
    dst_candidates = [] # 新位置候选[(r,c,新值)]
    for r in range(3):
        for c in range(3):
            old_val = board_save[r][c]
            new_val = board[r][c]
            if old_val == new_val:
                continue
            cell_no = r * 3 + c + 1
            diff_list.append((cell_no, old_val, new_val))
            if old_val != 2 and new_val == 2:
                src_candidates.append((r, c, old_val))
            elif old_val == 2 and new_val != 2:
                dst_candidates.append((r, c, new_val))
            else:
                if old_val != 2:
                    src_candidates.append((r, c, old_val))
                if new_val != 2:
                    dst_candidates.append((r, c, new_val))

    if not src_candidates or not dst_candidates:
        return

    src_r = src_c = dst_r = dst_c = -1
    src_color = 2
    dst_color = 2

    for (r1, c1, old_color) in src_candidates:
        for (r2, c2, new_color) in dst_candidates:
            if old_color == new_color:
                src_r, src_c, src_color = r1, c1, old_color
                dst_r, dst_c, dst_color = r2, c2, new_color
                break
        if src_r != -1:
            break

    if src_r == -1:
        src_r, src_c, src_color = src_candidates[0]
        dst_r, dst_c, dst_color = dst_candidates[0]

    diff_sig = tuple(diff_list) # 本次移位签名(用于稳定确认/去重)
    now_ms = time.ticks_ms()
    if board_move_candidate_sig != diff_sig:
        board_move_candidate_sig = diff_sig
        board_move_candidate_start_ms = now_ms
        return

    if time.ticks_diff(now_ms, board_move_candidate_start_ms) < BOARD_MOVE_CONFIRM_MS:
        return

    if board_move_last_report_sig == diff_sig and time.ticks_diff(now_ms, board_move_last_report_ms) < 2000:
        return

    src_no = src_r * 3 + src_c + 1 # 原位置棋格序号(1-9)
    dst_no = dst_r * 3 + dst_c + 1 # 新位置棋格序号(1-9)
    src_x, src_y = board_xy[src_r][src_c] # 原位置中心点(摄像头坐标)
    dst_x, dst_y = board_xy[dst_r][dst_c] # 新位置中心点(摄像头坐标)

    print(f"棋盘移位: 原{src_no}({src_x},{src_y}) -> 新{dst_no}({dst_x},{dst_y})")

    if src_x != 0 and src_y != 0 and dst_x != 0 and dst_y != 0:
        uart.write(f"(5,{src_x},{src_y},{dst_x},{dst_y})".encode())
    else:
        uart.write(f"(5,{src_no},{dst_no})".encode())

    board_move_last_report_sig = diff_sig
    board_move_last_report_ms = now_ms
    board_save = [row[:] for row in board]
    board_move_candidate_sig = None
    board_move_candidate_start_ms = 0


###########################################      屏幕ui设置       #########################################################
#if touch_flag == 1:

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
            img_lcd.draw_circle(center_x, center_y, 55, color=(0, 0, 0), fill=True)

            # 更新逻辑状态
            chess_status[index] = 0

        # 删除完后清空选名单
        delete_num = []
        # 可选：删除后重画一下棋盘线，防止被黑色圆圈盖掉一部分
        draw_chessborad()


def draw_button():
#    # 按钮 1: white (y=0, h=80)
#    img_lcd.draw_rectangle(0, 0, 120, 80, color=(255, 255, 255), thickness=2, fill=True)
#    # 25 是 y 偏移量，使其在 0-80 之间居中
#    img_lcd.draw_string_advanced(25, 25, 30, "white", color=(0, 0, 0), scale=2)

#    # 按钮 2: black (y=120, h=80)
#    img_lcd.draw_rectangle(0, 120, 120, 80, color=(128, 128, 128), thickness=2, fill=True)
#    # 120 + 25 = 145
#    img_lcd.draw_string_advanced(25, 145, 30, "black", color=(255, 255, 255), scale=2)

#    # 按钮 3: choose (y=240, h=80)
#    img_lcd.draw_rectangle(0, 240, 120, 80, color=(222, 127, 55), thickness=2, fill=True)
#    # 240 + 25 = 265
#    img_lcd.draw_string_advanced(15, 265, 30, "choose", color=(255, 255, 255), scale=2)

#    # 按钮 4: delete (y=360, h=80)
#    img_lcd.draw_rectangle(0, 360, 120, 80, color=(55, 127, 222), thickness=2, fill=True)
#    # 360 + 25 = 385
#    img_lcd.draw_string_advanced(15, 385, 30, "delete", color=(255, 255, 255), scale=2)


    img_lcd.draw_rectangle(0, 0, 120, 80, color=(255, 255, 255), thickness=2, fill=True)
    img_lcd.draw_string_advanced(25, 25, 30, "mode", color=(0, 0, 0), scale=2)

    img_lcd.draw_rectangle(800-120, 360, 120, 80, color=(55, 127, 222), thickness=2, fill=True)
    img_lcd.draw_string_advanced(800-110, 385, 30, "调整", color=(255, 255, 255), scale=2)

    img_lcd.draw_rectangle(800-120, 240, 120, 80, color=(125, 100, 180), thickness=2, fill=True)
    img_lcd.draw_string_advanced(685, 260, 30, "chess", color=(255, 255, 255), scale=2)



#def chesscolor_choose(x,y):
#    global choose_flag, chesscolor, current_pre_color
#    if 0 <= x <= 120 and 0 <= y <= 100: # 点击 white 按钮
#        current_pre_color = chesswhite
#        choose_flag = False
#    elif 0 <= x <= 120 and 120 <= y <= 210: # 点击 black 按钮
#        current_pre_color = chessblack
#        choose_flag = False

def chessmode_choose(x,y):
    global touch_flag
    if 0 <= x <= 120 and 0 <= y <= 100: # 点击 white 按钮
        touch_flag = 4

def draw_chessborad():
    img_lcd.draw_line(325, 15, 325, 465, color=(255, 255, 255))
    img_lcd.draw_line(475, 15, 475, 465, color=(255, 255, 255))
    img_lcd.draw_line(175, 165, 625, 165, color=(255, 255, 255))
    img_lcd.draw_line(175, 315, 625, 315, color=(255, 255, 255))
    img_lcd.draw_rectangle(175, 15, 450, 450, color=(255, 255, 255), thickness=2)

def check_chessborad(x, y):
    global chesscolor, choose_flag, chess_status, current_pre_color, chessnum, mode_flag, OK_flag
    global mode4_waiting_ok, mode4_board_before, mode4_board_after
    global mode4_pending_active, mode4_pending_kind, mode4_pending_piece_num, mode4_pending_target
    global mode4_pending_r, mode4_pending_c, mode4_pending_color, mode4_cmd_sent
    global board, board_save, play_flag, run_flag, ai_moved_flag, player_last_count, chess_removed_status
    if not (175 <= x <= 625): return

    areas = [
        chessarea_one, chessarea_two, chessarea_three,
        chessarea_four, chessarea_five, chessarea_six,
        chessarea_seven, chessarea_eight, chessarea_nine
    ]

    for index, area in enumerate(areas):
        if area[0] <= x <= area[0] + 150 and area[1] <= y <= area[1] + 150:
            if current_pre_color is not None and chessnum != 0:
                # 逻辑1：如果点击的是空棋盘，且之前按了 white/black 键
                if chess_status[index] == 0 and current_pre_color is not None:
                    if current_pre_color == chesswhite:
                        chess_status[index] = 3 # 设为预设白环
                    else:
                        chess_status[index] = 4 # 设为预设黑环

                    # 逻辑2：告诉你对应的空棋盘此时摄像头捕获的坐标
                    r, c = index // 3, index % 3
                    cam_x, cam_y = board_xy[r][c]

#                    print(f"({chessnum},{index+1})")
                    if mode_flag == 1 or mode_flag == 2:
                        uart.write(f"({mode_flag},{chessnum},{index+1+10})")
                        print(f"({mode_flag},{chessnum},{index+1+10})")
                        OK_flag = 'NO'
                        chessnum = 0
                        board_save = [row[:] for row in board]
                    elif mode_flag == 3:
                        print(f"({mode_flag},{chessnum},{cam_x}, {cam_y})")
                        uart.write(f"({mode_flag},{chessnum},{cam_x}, {cam_y})")
                        OK_flag = 'NO'
                        board_save = [row[:] for row in board]
                    elif mode_flag == 4 and OK_flag == 'OK' and (not mode4_waiting_ok):
                        if chessnum < 1 or chessnum > 10:
                            print("Mode4 manual: invalid chessnum")
                            break
                        if chess_removed_status[chessnum - 1] == 1:
                            print(f"Mode4 manual: piece {chessnum} already used")
                            break
                        next_chess_idx = index + 11 # 棋盘位置(11-19)
                        uart.write(f"(4,{chessnum},{next_chess_idx})".encode())
                        print(f"(4,{chessnum},{next_chess_idx})")

                        mode4_board_before = [row[:] for row in board] # 落子前棋盘
                        mode4_board_after = [row[:] for row in board] # 落子后棋盘
                        r2, c2 = index // 3, index % 3
                        color2 = 0 if 1 <= chessnum <= 5 else 1 # 棋子序号决定颜色(1-5黑/6-10白)
                        if mode4_board_after[r2][c2] == 2:
                            mode4_board_after[r2][c2] = color2

                        mode4_pending_active = True
                        mode4_pending_kind = "manual"
                        mode4_pending_piece_num = chessnum
                        mode4_pending_target = next_chess_idx
                        mode4_pending_r = r2
                        mode4_pending_c = c2
                        mode4_pending_color = color2

                        mode4_cmd_sent = True
                        mode4_waiting_ok = True
                        OK_flag = 'NO'
                        board_save = [row[:] for row in board]
                        ai_moved_flag = True
                        run_flag = 0 if color2 == 0 else 1
                        play_flag = 1
                        player_last_count = sum(1 for row in board for cell in row if cell != 2)
                        chessnum = 0
                        current_pre_color = None

                # 原有的 choose 逻辑保留...
                elif choose_flag == True:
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
        area = areas[index]
        c_x, c_y = area[0] + 75, area[1] + 75

        if status == 1: # 实心白
            img_lcd.draw_circle(c_x, c_y, 50, color=chesswhite, fill=True)
        elif status == 2: # 实心黑
            img_lcd.draw_circle(c_x, c_y, 50, color=chessblack, fill=True)
        elif status == 3: # 预设白环
            img_lcd.draw_circle(c_x, c_y, 50, color=chesswhite, thickness=5, fill=False)
        elif status == 4: # 预设黑环
            img_lcd.draw_circle(c_x, c_y, 50, color=chessblack, thickness=5, fill=False)

        if index in delete_num:
            img_lcd.draw_circle(c_x, c_y, 48, color=(222, 127, 55), thickness=5, fill=False)

def draw_clear_button():
    # 绘制清除按钮
    img_lcd.draw_rectangle(clear_button_area[0], clear_button_area[1], clear_button_area[2], clear_button_area[3], color=(255, 0, 0),fill=True)
    img_lcd.draw_string_advanced (clear_button_area[0] + 10, clear_button_area[1] + 10,30, "清除", color=(255, 255, 255), scale=2)

def check_clear_button(x, y):
    global chess_status, board, chess_counters, chess_last_seen_ms
    global player_last_count, mode4_hint_cell, mode4_hint_active, mode4_cmd_sent, ai_moved_flag
    if clear_button_area[0] <= x <= clear_button_area[0]+clear_button_area[2] and \
       clear_button_area[1] <= y <= clear_button_area[1]+clear_button_area[3]:
        img_lcd.clear()
        # 重置所有格子状态为 0
        for i in range(9):
            chess_status[i] = 0
            chess_counters[i] = 0
            chess_last_seen_ms[i] = 0
        board = [[2 for _ in range(3)] for _ in range(3)]
        player_last_count = 0
        mode4_hint_cell = (-1, -1)
        mode4_hint_active = False
        mode4_cmd_sent = False
        ai_moved_flag = False

def ui_change(x,y):
    global touch_flag
    if 670 <= x <= 800 and 350 <= y <= 480:
        touch_flag = 2

###########################################  阈值调整  ###################################################
#if touch_flag == 2:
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
        labels = ["L_MIN", "L_MAX", "A_MIN", "A_MAX", "B_MIN", "B_MAX"]

        # 循环绘制左侧 (减小) 和 右侧 (增大) 按钮
        for i in range(6):
            y_pos = 60 + i * 60
            # 左侧按钮 (对应减小索引 0-5)
            img_threshold.draw_rectangle(0, y_pos, 160, 40, color=button_color, fill=True)
            img_threshold.draw_string_advanced(20, y_pos + 5, 25, labels[i] + " -", color=text_color)

            # 右侧按钮 (对应增大索引 6-11)
            img_threshold.draw_rectangle(800-160, y_pos, 160, 40, color=button_color, fill=True)
            img_threshold.draw_string_advanced(800-140, y_pos + 5, 25, labels[i] + " +", color=text_color)

def key_choose(x, y):
    global touch_flag, threshold_current, color_threshold,show_msg, msg_timeout

    # --- 1. 左侧区域 ---
    if x < 160:
        if y < 40: # 返回
            touch_flag = 1
            return
        elif y > 440: # 归位
            for i in range(6):
                threshold_current[i] = [0, 255, 0, 255, 0, 255][i]
            show_msg = "滑块已归位"
            msg_timeout = 30
            # 删掉这里的 img_threshold.clear() 到 Display.show_image 的全部代码
            return
        elif (y - 60) % 60 < 40: # 修改阈值
            threshold_change((y - 60) // 60)
#            print(f"{threshold_current}")

    # --- 2. 右侧区域 ---
    elif x > 800 - 160:
        if y < 40: # 切换/功能按键
            show_msg="暂无功能"
            msg_timeout = 30
            return

        elif y > 440: # 保存
            # 更新阈值元组
            new_th = tuple([i - 128 for i in threshold_current])
            color_threshold[0] = new_th
            show_msg="保存成功"
            msg_timeout = 30
            return

        elif (y - 60) % 60 < 40:
            threshold_change((y - 60) // 60 + 6)
            print(f"{threshold_current}")


###########################################  模式选择  ###################################################
def check_return_button(x, y):
    global touch_flag, choose_list, chessnum, touch_pressed
    if 0 <= x <= 120 and 0 <= y <= 100:
        touch_flag = 1
        touch_pressed = True
def draw_of_mode():
    # --- 1. 返回按钮 (放在左上角或顶部) ---
    # 稍微偏离边缘，看起来更专业
    img_mode.draw_rectangle(20, 20, 120, 60, color=(255, 255, 255), thickness=2, fill=True)
    img_mode.draw_string_advanced(45, 35, 25, "Back", color=(0, 0, 0))

    # --- 核心配置 ---
    rect_w = 160  # 稍微加宽一点，显示 mode 文字更美观
    rect_h = 80
    screen_w = 800
    screen_h = 480
    start_x = (screen_w - rect_w) // 2  # 水平居中坐标: 320

    # 垂直间距计算：将屏幕等分为4份，每份中心放一个框
    # 区域中心点分别是 60, 180, 300, 420
    positions_y = [60, 180, 300, 420]
    modes = ["Mode 1", "Mode 2", "Mode 3", "Mode 4"]

    for i in range(4):
        # 计算当前矩形的起始 y (中心点 - 高度的一半)
        curr_y = positions_y[i] - (rect_h // 2)

        # 绘制矩形
        img_mode.draw_rectangle(start_x, curr_y, rect_w, rect_h, color=(255, 255, 255), thickness=2, fill=True)

        # 绘制文字 (手动微调偏移量以达到视觉居中)
        # x轴偏移：start_x + 矩形宽的1/4左右 (取决于字符串长度)
        # y轴偏移：curr_y + 矩形高的1/4左右
        img_mode.draw_string_advanced(start_x + 35, curr_y + 25, 30, modes[i], color=(0, 0, 0))

# --- 记得更新你的点击判定逻辑 ---
# Mode 1 的判定范围变为: x(320~480), y(20~100)
# Mode 2 的判定范围变为: x(320~480), y(140~220)
# ...以此类推
def check_mode_button(x, y):
    global mode_flag, touch_flag, show_msg, msg_timeout
    global OK_flag, mode4_waiting_ok, mode4_board_before, mode4_board_after, mode4_move_history
    global mode4_pending_active, mode4_pending_kind, mode4_pending_piece_num, mode4_pending_target
    global mode4_pending_r, mode4_pending_c, mode4_pending_color
    global mode4_cmd_sent, mode4_hint_active, mode4_hint_cell, player_last_count, play_flag, ai_moved_flag
    global mode4_player_base_board, mode4_player_candidate_active, mode4_player_candidate_start_ms, mode4_player_candidate_cells

    # --- 1. 返回按钮判定 ---
    # 矩形范围: x(20~140), y(20~80) -> (20+120=140, 20+60=80)
    if 20 <= x <= 140 and 20 <= y <= 80:
        touch_flag = 1  # 切换回界面 1
        show_msg = "Back to Main"
        msg_timeout = 30
        return

    # --- 2. Mode 选项判定 ---
    # 所有 Mode 的 X 轴范围都是相同的: 320 ~ 480
    if 320 <= x <= 480:
        # Mode 1: y(60-40 ~ 60+40) -> 20 ~ 100
        if 20 <= y <= 100:
            mode_flag = 1
            show_msg = "Mode 1"
            msg_timeout = 30
            return

        # Mode 2: y(180-40 ~ 180+40) -> 140 ~ 220
        elif 140 <= y <= 220:
            mode_flag = 2
            show_msg = "Mode 2"
            msg_timeout = 30
            return

        # Mode 3: y(300-40 ~ 300+40) -> 260 ~ 340
        elif 260 <= y <= 340:
            mode_flag = 3
            show_msg = "Mode 3"
            msg_timeout = 30
            return

        # Mode 4: y(420-40 ~ 420+40) -> 380 ~ 460
        elif 380 <= y <= 460:
            mode_flag = 4
            show_msg = "Mode 4"
            msg_timeout = 30
            OK_flag = 'OK'
            mode4_waiting_ok = False
            mode4_board_before = None
            mode4_board_after = None
            mode4_move_history = []
            mode4_pending_active = False
            mode4_pending_kind = ""
            mode4_pending_piece_num = 0
            mode4_pending_target = 0
            mode4_pending_r = -1
            mode4_pending_c = -1
            mode4_pending_color = 2
            mode4_cmd_sent = False
            mode4_hint_active = False
            mode4_hint_cell = (-1, -1)
            player_last_count = 0
            play_flag = 1
            ai_moved_flag = False
            mode4_player_base_board = [row[:] for row in board]
            mode4_player_candidate_active = False
            mode4_player_candidate_start_ms = 0
            mode4_player_candidate_cells = []
            return


##########################################################################################################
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
#    sensor.auto_focus(1)
    sensor.set_hmirror(True)
    sensor.set_vflip(True)

    # 初始化显示器
    if DISPLAY_MODE == "VIRT":
        Display.init(Display.VIRT, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, fps=60)
    elif DISPLAY_MODE == "LCD":
        Display.init(Display.ST7701, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, to_ide=True)
    elif DISPLAY_MODE == "HDMI":
        Display.init(Display.LT9611, width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT, to_ide=True)



    MediaManager.init()
    sensor.run()

    img_lcd = image.Image(width, height, image.RGB565)
    img_threshold = image.Image(width, height, image.RGB565)
    img_chess = image.Image(width, height, image.RGB565)
    img_mode = image.Image(width, height, image.RGB565)


    while True:
        os.exitpoint()
        img_cam = sensor.snapshot(chn=CAM_CHN_ID_0)


        img_lcd.clear()
        redraw_existing_chess()

        points = tp.read()
        ix, iy = -1, -1
        if len(points) > 0:
            ix = width - points[0].x
            iy = height - points[0].y

        if touch_flag == 1:

            p = tp.read(1)
            if p != ():
                for idx, point in enumerate(p, start=1):
                    inverted_x = width - point.x
                    inverted_y = height - point.y

        if touch_flag == 1:
            img_lcd.clear()
            redraw_existing_chess()

            p = tp.read(1)
            if p != ():
                if not touch_pressed: # 只有在手指新按下时才判定
                    point = p[0]
                    inverted_x = width - point.x
                    inverted_y = height - point.y

                    # 按照逻辑优先级排列，先判断界面切换按钮
                    chessmode_choose(inverted_x, inverted_y)
                    if touch_flag == 1: # 如果没切换到模式界面，再判断其它的
                        ui_change(inverted_x, inverted_y) # 修正：这里传入 inverted 坐标

                    if touch_flag == 1: # 依然在主界面，再判断功能按钮
                        check_clear_button(inverted_x, inverted_y)
                        chess_choose(inverted_x, inverted_y)
                        check_chessborad(inverted_x, inverted_y)
                        chess_delete(inverted_x, inverted_y)
                        check_chess_button(inverted_x, inverted_y)

                    touch_pressed = True # 锁定，直到手指抬起
            else:
                touch_pressed = False # 手指抬起，解锁

            draw_chessborad()      # 绘制棋盘线 (必须调用!)
            draw_button()          # 绘制主界面按钮 (必须调用!)
            redraw_existing_chess() # 绘制已有的棋子
            if mode_flag == 4:
                draw_mode4_hint()
            draw_clear_button()    # 绘制清除按钮

            img_lcd_rotated = img_lcd.rotation_corr(z_rotation=180)
            Display.show_image(img_lcd_rotated)

        elif touch_flag == 2:
            img_threshold.draw_rectangle(0, 0, width, height, color=(255, 255, 255), fill=True)
            img_show = img_cam.copy()
            img_show.binary([[i - 128 for i in threshold_current]])
            img_threshold.draw_image(img_show, (width - img_show.width()) // 2, (height - img_show.height()) // 2)
            img_threshold.draw_rectangle((width - img_show.width()) // 2 - 1,
                                         (height - img_show.height()) // 2 - 1,
                                         img_show.width() + 2,
                                         img_show.height() + 2,
                                         color=(0, 0, 0), thickness=2)
            button_threshold()

            if ix != -1:
                key_choose(ix, iy)

            if msg_timeout > 0:
                # 绘制一个黑色背景框，增加对比度
                img_threshold.draw_rectangle(280, 190, 240, 60, color=(0, 0, 0), fill=True)
                # 绘制提示文字
                img_threshold.draw_string_advanced(310, 205, 30, show_msg, color=(255, 255, 0))
                msg_timeout -= 10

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

        elif touch_flag == 3:
            img_chess.clear()
            p = tp.read(1)

            if p != ():
                if not touch_pressed:
                    point = p[0]
                    inverted_x = width - point.x
                    inverted_y = height - point.y

                    # 执行逻辑
                    check_return_button(inverted_x, inverted_y)
                    check_chess_touch(inverted_x, inverted_y)
                    check_reset_button(inverted_x, inverted_y)

                    touch_pressed = True
            else:
                touch_pressed = False
            draw_of_chess()
            draw_chess_with_outline()
            img_chess_rotated = img_chess.rotation_corr(z_rotation=180)
            Display.show_image(img_chess_rotated)

        elif touch_flag == 4:
            img_mode.clear()
            p = tp.read(1)

            if p != ():
                if not touch_pressed:
                    point = p[0]
                    inverted_x = width - point.x
                    inverted_y = height - point.y

                    # 执行逻辑
                    check_return_button(inverted_x, inverted_y)
                    check_mode_button(inverted_x, inverted_y)


                    touch_pressed = True
            else:
                touch_pressed = False
            draw_of_mode()

            if msg_timeout > 0:
                # 绘制一个黑色背景框，增加对比度
                img_mode.draw_rectangle(280, 190, 240, 60, color=(125,125,125), fill=True)
                # 绘制提示文字
                img_mode.draw_string_advanced(310, 205, 30, show_msg, color=(255, 255, 0))
                msg_timeout -= 10

            img_chess_rotated = img_mode.rotation_corr(z_rotation=180)
            Display.show_image(img_chess_rotated)

        uart_data = uart.read() # 串口接收缓存(类型通常为bytes)
        if uart_data:
            if isinstance(uart_data, bytes) and (b'OK' in uart_data):
                OK_flag = 'OK'
            elif isinstance(uart_data, str) and ('OK' in uart_data):
                OK_flag = 'OK'

        if mode_flag == 4 and OK_flag == 'OK' and mode4_waiting_ok and mode4_pending_active:
            mode4_waiting_ok = False
            mode4_waiting_confirm = True
            mode4_confirm_start_ms = 0

        if OK_flag == 'OK' and flag_blob:
            blob_xy()
        elif OK_flag == 'OK':
            rects = img_cam.find_rects(threshold=15000)
            if rects:
                best_rect = _select_best_rect(rects, (cx_rect, cy_rect))  # 根据连续性选择矩形，避免旋转后丢跟踪
                if best_rect:
                    cx_rect = best_rect.x() + best_rect.w() // 2  # 矩形中心x(用于下一帧连续跟踪)
                    cy_rect = best_rect.y() + best_rect.h() // 2  # 矩形中心y(用于下一帧连续跟踪)
                    cx_5 = cx_rect  # 保持原变量语义：用于调试/显示的参考中心x
                    cy_5 = cy_rect  # 保持原变量语义：用于调试/显示的参考中心y

                    corners_raw = best_rect.corners()  # 原始角点(顺序不固定)
                    p_tl, p_tr, p_bl, p_br = _order_quad_points(corners_raw)  # 角点重排：左上/右上/左下/右下
                    print(f"{best_rect.x()},{best_rect.y()}")
                    for i in range(3):
                        for j in range(3):
                            board_xy[i][j] = get_cell_center(p_tl, p_tr, p_bl, p_br, i, j)  # 更新每格中心点(0行对应上排，修正1-3与7-9上下互换)

            if mode_flag == 4 and OK_flag == 'OK' and mode4_waiting_confirm and mode4_pending_active and mode4_pending_r != -1:
                _update_piece_detection_by_cells(img_cam)
                idx = mode4_pending_r * 3 + mode4_pending_c # pending格子索引(0-8)
                now_ms = time.ticks_ms() # 当前时间戳(ms)
                if mode4_pending_color == 0:
                    stable_ok = (cell_black_score[idx] >= CELL_SCORE_ON and cell_black_score[idx] >= cell_white_score[idx] + 2)
                elif mode4_pending_color == 1:
                    stable_ok = (cell_white_score[idx] >= CELL_SCORE_ON and cell_white_score[idx] >= cell_black_score[idx] + 2)
                else:
                    stable_ok = False

                if stable_ok:
                    if mode4_confirm_start_ms == 0:
                        mode4_confirm_start_ms = now_ms
                    elif time.ticks_diff(now_ms, mode4_confirm_start_ms) >= MODE4_CONFIRM_MS:
                        if mode4_board_after is not None:
                            board = [row[:] for row in mode4_board_after]

                        if mode4_pending_color == 0:
                            chess_status[idx] = 2 # 黑子(实心)
                        elif mode4_pending_color == 1:
                            chess_status[idx] = 1 # 白子(实心)
                        chess_last_seen_ms[idx] = now_ms

                        mode4_move_history.append((mode4_board_before, mode4_board_after, mode4_pending_piece_num, mode4_pending_target, mode4_pending_kind))
                        if len(mode4_move_history) > 10:
                            mode4_move_history.pop(0)

                        if mode4_pending_kind == "manual":
                            run_flag = 0 if mode4_pending_color == 0 else 1 # 装置手动先手时，装置颜色=该棋颜色
                            play_flag = 1 # 下一步轮到玩家
                            ai_moved_flag = True
                        else:
                            play_flag = 1

                        if 1 <= mode4_pending_piece_num <= 10:
                            chess_removed_status[mode4_pending_piece_num - 1] = 1 # 确认落子后才将该棋子标记为已使用

                        mode4_pending_active = False
                        mode4_pending_kind = ""
                        mode4_pending_piece_num = 0
                        mode4_pending_target = 0
                        mode4_pending_r = -1
                        mode4_pending_c = -1
                        mode4_pending_color = 2
                        mode4_cmd_sent = False
                        mode4_waiting_confirm = False
                        mode4_confirm_start_ms = 0
                        player_last_count = sum(1 for row in board for cell in row if cell != 2)
                        mode4_player_base_board = [row[:] for row in board]
                else:
                    mode4_confirm_start_ms = 0


            # 识别圆
            circles = img_cam.find_circles(roi=(85,30,100,100),threshold=3000)
            for circle in circles:
                cx = circle.x()
                cy = circle.y()
                radius = circle.r()

                if MIN_CIRCLE_R <= radius <= MAX_CIRCLE_R:  # 圆半径范围过滤(更兼容透视/距离变化)
                    color_guess = _detect_piece_color_by_sampling(img_cam, cx, cy) # 用周边采样判色(抗高光/阴影)
                    if color_guess == 1:
                        img_cam.draw_circle(circle.circle(), color=(1, 147, 230), thickness=3)
                        if not (mode_flag == 4 and (mode4_waiting_ok or mode4_waiting_confirm or mode4_pending_active)):
                            chessboard(1, cx, cy,board_xy)
                    elif color_guess == 0:
                        img_cam.draw_circle(circle.circle(), color=(230, 147, 230), thickness=3)
                        if not (mode_flag == 4 and (mode4_waiting_ok or mode4_waiting_confirm or mode4_pending_active)):
                            chessboard(0, cx, cy,board_xy)
                    else:
                        lab_img = img_cam.get_pixel(cx, cy)

                         ##检查颜色并更新棋盘
                        if 60 < lab_img[0] and 60 < lab_img[1] and 65 < lab_img[2]:  # 白色阈值
                            img_cam.draw_circle(circle.circle(), color=(1, 147, 230), thickness=3)
                            if not (mode_flag == 4 and (mode4_waiting_ok or mode4_waiting_confirm or mode4_pending_active)):
                                chessboard(1, cx, cy,board_xy)
                        elif lab_img[0] < 60 and lab_img[1] < 60 and lab_img[2] < 60:  # 黑色阈值
                            img_cam.draw_circle(circle.circle(), color=(230, 147, 230), thickness=3)
                            if not (mode_flag == 4 and (mode4_waiting_ok or mode4_waiting_confirm or mode4_pending_active)):
                                chessboard(0, cx, cy,board_xy)
#                    print(f"{lab_img}")
                    print(f"{cx},{cy}")

            _update_piece_detection_by_cells(img_cam)

            blobs = img_cam.find_blobs(color_threshold, area_threshold=100, pixels_threshold=400, margin=10)
            if blobs:
                for blob in blobs:
                    cx = blob.x() + blob.w() // 2  # 色块中心坐标
                    cy = blob.y() + blob.h() // 2
                    corner = blob.corners()
                    chessboard(2, cx, cy,board_xy)  # 2 表示无棋子

            now_ms = time.ticks_ms() # 当前时间戳(ms)
            for i in range(9):
                if chess_status[i] in [1, 2]:
                    last_ms = chess_last_seen_ms[i] # 该格子最后一次识别到棋子的时间
                    if last_ms != 0 and time.ticks_diff(now_ms, last_ms) > PIECE_HOLD_MS:
                        chess_status[i] = 0
                        chess_last_seen_ms[i] = 0
                        r, c = i // 3, i % 3
                        board[r][c] = 2

            _check_board_move_when_idle_and_report()

        if touch_flag == 1 and mode_flag == 4:
            handle_mode4_logic()
        for r in range(3):
            for c in range(3):
                target_x, target_y = board_xy[r][c]
                if target_x != 0:  # 只有坐标有效才画
                    num_str = str(r * 3 + (c + 1))
                    # 颜色可以根据 board[r][c] 来变，或者统一用白色
                    img_cam.draw_string_advanced(int(target_x) - 5, int(target_y) - 10, 15, num_str, (255, 255, 255))

        img_cam.compressed_for_ide()  # 压缩图像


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
