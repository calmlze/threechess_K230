# bilibili搜索学不会电磁场看教程
# 第一课，我们先简单跑个摄像头程序
import time
import os
import sys

from media.sensor import *
from media.display import *
from media.media import *
import time


sensor = None


try:
    print("camera_test")
    sensor = Sensor(width = 400,height = 240)
    sensor.reset()

    # 鼠标悬停在函数上可以查看允许接收的参数
    sensor.set_framesize(width = 400,height = 240)
    sensor.set_pixformat(Sensor.RGB565)

    Display.init(Display.ST7701,width = 800,height = 480, to_ide=True)
    # 初始化媒体管理器
    MediaManager.init()
    # 启动 sensor
    sensor.run()

    clock = time.clock()


    while True:
        clock.tick() #每一次循环开始都跳一个tick
        os.exitpoint()
        img = sensor.snapshot(chn=CAM_CHN_ID_0)

         #新定义一个img变量用来处理灰度模式下的颜色识别，最后图像显示就不会只是黑白，而是可以出现彩色
        img_rect = img.to_grayscale(copy = True) #通过转换成灰度模式加快识别，写上copy=True不会出现覆盖原来彩色的图像显示情况
        img_rect = img_rect.binary([((143, 165))]) #将图像设为二值化（由0，1构成）

        rects = img.find_rects(roi = (100,0,200,240),threshold=6000)

        if not rects == None:
            for rect in rects: #for循环遍历列表
                corner = rect.corners()
                #列表中有四个子列表：[ [x1,y1],[x2,y2],[x3,y3],[x4,y4] ],
                #将其中两个子列表坐标代入绘制线段函数即可绘制以子列表1为起点子列表2为终点的线段
                img.draw_line(corner[0][0],corner[0][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
                img.draw_line(corner[2][0],corner[2][1],corner[1][0],corner[1][1],color=(0,0,255),thickness = 5)
                img.draw_line(corner[2][0],corner[2][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
                img.draw_line(corner[0][0],corner[0][1],corner[3][0],corner[3][1],color=(0,0,255),thickness = 5)
                cx = rect.cx()
                cy = rect.cy()
                print("{cx},{cy}")



        img.draw_string_advanced(100,10,50,"1",color = (0,255,0))
        img.draw_string_advanced(200,10,50,"2",color = (0,255,0))
        img.draw_string_advanced(300,10,50,"3",color = (0,255,0))




        img.draw_string_advanced(10,10,30,"fps:{}".format(clock.fps()),color = (255,0,0))
        img.compressed_for_ide()  #将整个画面放大至帧缓冲区
        Display.show_image(img,x=200,y=120)
        print("fps:{}".format(clock.fps()))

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
