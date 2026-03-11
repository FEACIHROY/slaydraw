import cv2
import numpy as np
import pyautogui
import time
import os
import sys
import keyboard
from PIL import Image
import win32api
import win32con

# ================= 配置区域 =================
# 图片路径
IMAGE_PATH = "test.png"

# 鼠标按键配置
MOUSE_BUTTON = 'left' 

# 绘制速度 (秒/点)
DRAW_SPEED = 0.0001 

# 缩放比例
SCALE_FACTOR = 0.1

# 二值化阈值 (0-255)
THRESHOLD_VALUE = 120

# 轮廓简化程度
CONTOUR_APPROX_EPSILON = 1

# 快捷键配置
START_KEY = 'f9'   # 开始
STOP_KEY = 'esc'   # 停止

draw_stopped = False
# ===========================================

def load_and_process_image(path):
    """
    读取图片，二值化，并提取连续的轮廓坐标点
    """
    if not os.path.exists(path):
        print(f"错误：找不到文件 '{path}'")
        print(f"当前工作目录: {os.getcwd()}")
        sys.exit(1)

    print(f"[1/4] 正在加载并处理图片：{path} ...")
    
    # 1. 使用 PIL 读取图片（更好地处理中文字符路径）
    try:
        pil_img = Image.open(path).convert('L')  # 转换为灰度图
        img = np.array(pil_img)
    except Exception as e:
        print(f"错误：无法读取图片：{e}")
        sys.exit(1)

    # 2. 二值化 (反转：让线条变白，背景变黑，方便 findContours 查找白色物体)
    # cv2.THRESH_BINARY_INV: 小于阈值的变255(白)，大于的变0(黑)
    _, binary = cv2.threshold(img, THRESHOLD_VALUE, 255, cv2.THRESH_BINARY_INV)

    # 3. 查找轮廓
    # RETR_TREE: 检测所有轮廓，包括内部轮廓
    # CHAIN_APPROX_SIMPLE: 压缩水平、垂直和对角线段，只保留端点
    contours, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    all_points = []
    total_pixels = 0

    print(f"[2/4] 检测到 {len(contours)} 个独立线条区域。正在生成路径...")

    for cnt in contours:
        # 过滤掉太小的噪点 (面积小于 10 像素的忽略)
        if cv2.contourArea(cnt) < 10:
            continue
            
        # 可选：简化轮廓，减少点数，使线条更平滑
        epsilon = CONTOUR_APPROX_EPSILON
        approx = cv2.approxPolyDP(cnt, epsilon, True)
        
        # 将轮廓点转换为列表 [(x,y), (x,y)...]
        # 注意：OpenCV 返回的点是 [[x,y]] 格式，需要展平
        for point in approx:
            x, y = point[0]
            all_points.append((x, y))
            total_pixels += 1
        
        # 在每个轮廓结束后，添加一个标记，告诉绘制函数要"抬笔"
        # 我们用一个特殊的元组 ('LIFT', 0, 0) 作为标记
        all_points.append(('LIFT', 0, 0))

    if total_pixels == 0:
        print("警告：未检测到任何线条。请尝试调整 THRESHOLD_VALUE 或检查图片是否为黑白线稿。")
        return []

    print(f"   -> 共生成 {total_pixels} 个有效坐标点。")
    return all_points

def draw_sequence(points, start_screen_x, start_screen_y):
    """
    控制鼠标按顺序绘制点
    """
    global draw_stopped
    
    print(f"[3/4] 准备绘制。按键模式：[{MOUSE_BUTTON.upper()}]")
    print(f"   -> 请确保鼠标已移至画布起始点！")
    print(f"   -> 按 [{START_KEY.upper()}] 开始绘制，按 [{STOP_KEY.upper()}] 停止绘制")
    
    draw_stopped = False
    
    def on_stop_key(event):
        global draw_stopped
        draw_stopped = True
    
    keyboard.on_press_key(STOP_KEY, on_stop_key)
    
    while True:
        if keyboard.is_pressed(START_KEY):
            print("   -> 开始绘制！")
            break
        if keyboard.is_pressed(STOP_KEY):
            print("\n已取消绘制。")
            keyboard.unhook_all()
            return
        time.sleep(0.1)

    screen_width, screen_height = pyautogui.size()
    
    # 鼠标控制函数
    def move_mouse(x, y):
        win32api.SetCursorPos((x, y))
    
    def mouse_down():
        if MOUSE_BUTTON == 'left':
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        else:
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
    
    def mouse_up():
        if MOUSE_BUTTON == 'left':
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        else:
            win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
    
    def mouse_drag(x, y):
        win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, 
                            x * 65535 // screen_width, y * 65535 // screen_height, 0, 0)
    
    try:
        is_pen_down = False
        
        first_point = None
        for p in points:
            if p[0] != 'LIFT':
                first_point = p
                break
        
        if first_point:
            fx, fy = first_point
            tx = int(start_screen_x + fx * SCALE_FACTOR)
            ty = int(start_screen_y + fy * SCALE_FACTOR)
            
            if 0 <= tx < screen_width and 0 <= ty < screen_height:
                move_mouse(tx, ty)
            else:
                print(f"警告：起始点 ({tx}, {ty}) 超出屏幕范围，请调整 SCALE_FACTOR 或起始位置。")
                keyboard.unhook_all()
                return

        # 预计算所有目标坐标，减少实时计算
        target_points = []
        for pt in points:
            if pt[0] != 'LIFT':
                x, y = pt
                target_x = int(start_screen_x + x * SCALE_FACTOR)
                target_y = int(start_screen_y + y * SCALE_FACTOR)
                if 0 <= target_x < screen_width and 0 <= target_y < screen_height:
                    target_points.append((target_x, target_y))
                else:
                    target_points.append(None)
            else:
                target_points.append('LIFT')

        # 绘制所有点
        for i, target in enumerate(target_points):
            if draw_stopped:
                print("\n已通过快捷键停止绘制！")
                if is_pen_down:
                    mouse_up()
                keyboard.unhook_all()
                return
            
            if target == 'LIFT':
                if is_pen_down:
                    mouse_up()
                    is_pen_down = False
                continue
            
            if target is None:
                continue
            
            target_x, target_y = target

            if not is_pen_down:
                move_mouse(target_x, target_y)
                mouse_down()
                is_pen_down = True
                time.sleep(0.01)
            else:
                mouse_drag(target_x, target_y)
                time.sleep(DRAW_SPEED)
            
            if i % 200 == 0:
                print(f"   -> 绘制进度：{i}/{len(target_points)}", end='\r')

        if is_pen_down:
            mouse_up()
            
        print("\n[4/4] 绘制完成！")

    except KeyboardInterrupt:
        print("\n用户手动中断！")
        if is_pen_down:
            mouse_up()
    except Exception as e:
        print(f"\n发生错误：{e}")
        if is_pen_down:
            mouse_up()
    finally:
        keyboard.unhook_all()

def main():
    print("=== 地图绘画工具 ===")
    print(f"配置：图片={IMAGE_PATH}, 按键={MOUSE_BUTTON}, 速度={DRAW_SPEED}s/点")
    
    path_points = load_and_process_image(IMAGE_PATH)
    
    if not path_points:
        return

    print("\n请将鼠标移动到绘图软件的画布【左上角】起始位置。")
    print(f"准备好后按 [{START_KEY.upper()}] 锁定坐标并开始，按 [{STOP_KEY.upper()}] 退出")
    
    while True:
        if keyboard.is_pressed(START_KEY):
            current_x, current_y = pyautogui.position()
            print(f"已锁定起始坐标：X={current_x}, Y={current_y}")
            break
        if keyboard.is_pressed(STOP_KEY):
            print("已退出程序。")
            return
        time.sleep(0.1)
    
    draw_sequence(path_points, current_x, current_y)

if __name__ == "__main__":
    main()