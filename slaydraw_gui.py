import cv2
import numpy as np
import pyautogui
import time
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext
from PIL import Image, ImageTk
import win32api
import win32con
import win32gui
import keyboard
import threading
from pynput import keyboard as pynput_keyboard

# 全局变量
draw_stopped = False
is_drawing = False
start_key_pressed = False
stop_key_pressed = False

def get_open_windows():
    """获取当前打开的窗口列表"""
    windows = []
    
    def enum_windows_callback(hwnd, extra):
        if win32gui.IsWindowVisible(hwnd):
            window_title = win32gui.GetWindowText(hwnd)
            if window_title:
                windows.append(window_title)
        return True
    
    win32gui.EnumWindows(enum_windows_callback, None)
    return windows

class DrawApp:
    def __init__(self, root):
        self.root = root
        self.root.title("杀戮尖塔地图绘画")
        self.root.geometry("1000x900")
        self.root.resizable(True, True)
        
        self.image_path = ""
        self.image_label = None
        self.preview_image = None
        self.points = []
        self.is_drawing = False
        
        # 配置变量
        self.path_var = tk.StringVar(value="未选择图片")
        self.mouse_button = 'left'
        self.draw_speed = 0.001
        self.scale_factor = 0.1  # 缩放比例
        self.threshold = 120
        self.contour_epsilon = 1.0
        self.start_key = 'f9'
        self.stop_key = 'esc'
        self.window_title = '画图'  # 目标窗口标题
        self.draw_mode = 'image'  # 绘制模式：image 或 text
        self.text_content = 'Hello World'  # 文字内容
        self.font_size = 150  # 字体大小
        
        # 界面变量
        self.text_frame = None
        
        self.setup_ui()
        
        # 自动检测屏幕分辨率并配置参数
        self.detect_screen_resolution()
        
    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        left_frame = ttk.Frame(main_frame)
        left_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=2)
        main_frame.rowconfigure(0, weight=1)
        
        self.create_config_panel(left_frame)
        self.create_image_panel(left_frame)
        self.create_control_panel(left_frame)
        self.create_log_panel(right_frame)
        
    def create_config_panel(self, parent):
        self.config_frame = ttk.LabelFrame(parent, text="配置信息", padding="10")
        self.config_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 模式选择（放在最上面）
        ttk.Label(self.config_frame, text="绘制模式:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.draw_mode_var = tk.StringVar(value="image")  # image 或 text
        mode_frame = ttk.Frame(self.config_frame)
        mode_frame.grid(row=0, column=1, sticky=tk.W, pady=2, padx=5)
        
        ttk.Radiobutton(mode_frame, text="画图", variable=self.draw_mode_var, value="image", command=self.update_mode_ui).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(mode_frame, text="文字", variable=self.draw_mode_var, value="text", command=self.update_mode_ui).pack(side=tk.LEFT, padx=5)
        
        # 图片路径显示和上传按钮
        path_frame = ttk.Frame(self.config_frame)
        path_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
        
        ttk.Label(path_frame, text="图片路径:").pack(side=tk.LEFT, padx=5)
        path_entry = ttk.Entry(path_frame, textvariable=self.path_var, state='readonly', width=20)
        path_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        # 添加一个新的上传按钮，放在路径输入框旁边
        upload_btn = tk.Button(path_frame, text="上传", command=self.upload_image, bg='lightgreen', fg='white')
        upload_btn.pack(side=tk.RIGHT, padx=5)
        
        # 文字输入（默认隐藏）
        self.text_frame = ttk.Frame(self.config_frame)
        ttk.Label(self.text_frame, text="文字内容:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.text_var = tk.StringVar(value="Hello World")
        ttk.Entry(self.text_frame, textvariable=self.text_var, width=20).grid(row=0, column=1, sticky=tk.W, pady=2, padx=5)
        
        ttk.Label(self.text_frame, text="字体大小:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.font_size_var = tk.IntVar(value=self.font_size)
        ttk.Spinbox(self.text_frame, from_=12, to=200, increment=4, textvariable=self.font_size_var, width=10).grid(row=1, column=1, sticky=tk.W, pady=2, padx=5)
        
        # 目标窗口选择
        ttk.Label(self.config_frame, text="目标窗口:").grid(row=2, column=0, sticky=tk.W, pady=2)
        
        # 获取当前打开的窗口列表
        windows = get_open_windows()
        self.window_title_var = tk.StringVar(value="画图")
        
        # 创建下拉选择框
        window_combo = ttk.Combobox(self.config_frame, textvariable=self.window_title_var, values=windows, width=20)
        window_combo.grid(row=2, column=1, sticky=tk.W, pady=2, padx=5)
        
        # 添加刷新按钮
        refresh_btn = ttk.Button(self.config_frame, text="刷新", command=lambda: self.refresh_window_list(window_combo))
        refresh_btn.grid(row=2, column=2, sticky=tk.W, pady=2, padx=5)
        
        # 绑定选择事件
        window_combo.bind("<<ComboboxSelected>>", lambda e: setattr(self, 'window_title', self.window_title_var.get()))
        
        ttk.Label(self.config_frame, text="鼠标按键:").grid(row=3, column=0, sticky=tk.W, pady=2)
        mouse_combo = ttk.Combobox(self.config_frame, values=['left', 'right'], state='readonly', width=8)
        mouse_combo.set(self.mouse_button)
        mouse_combo.grid(row=3, column=1, sticky=tk.W, pady=2, padx=5)
        mouse_combo.bind("<<ComboboxSelected>>", lambda e: setattr(self, 'mouse_button', mouse_combo.get()))
        
        ttk.Label(self.config_frame, text="绘制速度:").grid(row=4, column=0, sticky=tk.W, pady=2)
        speed_spin = ttk.Spinbox(self.config_frame, from_=0.0001, to=0.1, increment=0.0001, width=10)
        speed_spin.set(self.draw_speed)
        speed_spin.grid(row=4, column=1, sticky=tk.W, pady=2, padx=5)
        speed_spin.bind("<Return>", lambda e: setattr(self, 'draw_speed', float(speed_spin.get())))
        
        ttk.Label(self.config_frame, text="缩放比例:").grid(row=5, column=0, sticky=tk.W, pady=2)
        scale_spin = ttk.Spinbox(self.config_frame, from_=0.1, to=2.0, increment=0.1, width=10)
        scale_spin.set(self.scale_factor)
        scale_spin.grid(row=5, column=1, sticky=tk.W, pady=2, padx=5)
        scale_spin.bind("<Return>", lambda e: setattr(self, 'scale_factor', float(scale_spin.get())))
        scale_spin.bind("<FocusOut>", lambda e: setattr(self, 'scale_factor', float(scale_spin.get())))
        
        ttk.Label(self.config_frame, text="二值化阈值:").grid(row=6, column=0, sticky=tk.W, pady=2)
        self.threshold_spin = ttk.Spinbox(self.config_frame, from_=0, to=255, increment=10, width=10)
        self.threshold_spin.set(self.threshold)
        self.threshold_spin.grid(row=6, column=1, sticky=tk.W, pady=2, padx=5)
        self.threshold_spin.bind("<Return>", lambda e: setattr(self, 'threshold', int(self.threshold_spin.get())))
        
        ttk.Label(self.config_frame, text="轮廓简化:").grid(row=7, column=0, sticky=tk.W, pady=2)
        self.contour_spin = ttk.Spinbox(self.config_frame, from_=0.1, to=5.0, increment=0.1, width=10)
        self.contour_spin.set(self.contour_epsilon)
        self.contour_spin.grid(row=7, column=1, sticky=tk.W, pady=2, padx=5)
        self.contour_spin.bind("<Return>", lambda e: setattr(self, 'contour_epsilon', float(self.contour_spin.get())))
        
        ttk.Label(self.config_frame, text="开始快捷键:").grid(row=8, column=0, sticky=tk.W, pady=2)
        start_combo = ttk.Combobox(self.config_frame, values=['f9', 'f10', 'f11', 'f12', 'space', 'enter'], state='readonly', width=8)
        start_combo.set(self.start_key)
        start_combo.grid(row=8, column=1, sticky=tk.W, pady=2, padx=5)
        start_combo.bind("<<ComboboxSelected>>", lambda e: setattr(self, 'start_key', start_combo.get()))
        
        ttk.Label(self.config_frame, text="停止快捷键:").grid(row=9, column=0, sticky=tk.W, pady=2)
        stop_combo = ttk.Combobox(self.config_frame, values=['esc', 'q', 's'], state='readonly', width=8)
        stop_combo.set(self.stop_key)
        stop_combo.grid(row=9, column=1, sticky=tk.W, pady=2, padx=5)
        stop_combo.bind("<<ComboboxSelected>>", lambda e: setattr(self, 'stop_key', stop_combo.get()))
        
        # 添加刷新图像按钮
        self.refresh_image_btn = ttk.Button(self.config_frame, text="刷新图像", command=self.refresh_image)
        self.refresh_image_btn.grid(row=10, column=0, columnspan=3, pady=5)
        
        self.config_frame.columnconfigure(1, weight=1)
        
    def create_image_panel(self, parent):
        image_frame = ttk.LabelFrame(parent, text="图片预览", padding="10")
        image_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        self.image_canvas = tk.Canvas(image_frame, width=300, height=300, bg='white')
        self.image_canvas.pack()
        
        btn_frame = ttk.Frame(image_frame)
        btn_frame.pack(fill=tk.X, pady=5)
        
        # 使用 tk.Button 代替 ttk.Button，确保兼容性
        upload_btn = tk.Button(btn_frame, text="上传图片", command=self.upload_image, bg='lightblue')
        upload_btn.pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="清除", command=self.clear_image).pack(side=tk.LEFT, padx=5)
        
        parent.rowconfigure(1, weight=1)
        
    def create_control_panel(self, parent):
        control_frame = ttk.LabelFrame(parent, text="控制面板", padding="10")
        control_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.start_btn = ttk.Button(control_frame, text="开始绘制 (F9)", command=self.start_drawing, state='disabled')
        self.start_btn.pack(fill=tk.X, pady=2)
        
        self.stop_btn = ttk.Button(control_frame, text="停止绘制 (ESC)", command=self.stop_drawing, state='disabled')
        self.stop_btn.pack(fill=tk.X, pady=2)
        
        ttk.Separator(control_frame, orient='horizontal').pack(fill='x', pady=5)
        
        ttk.Label(control_frame, text="使用说明:\n1. 上传图片\n2. 调整参数\n3. 打开绘图软件\n4. 将鼠标移到画布左上角\n5. 点击开始绘制\n6. 按 ESC 停止", 
                 justify=tk.LEFT, foreground='gray').pack(anchor=tk.W)
        
    def create_log_panel(self, parent):
        log_frame = ttk.LabelFrame(parent, text="日志", padding="10")
        log_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 0))
        
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, width=40, height=30, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        btn_frame = ttk.Frame(log_frame)
        btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(btn_frame, text="清空日志", command=self.clear_log).pack(side=tk.RIGHT)
        
    def upload_image(self):
        try:
            self.log("点击了上传图片按钮")
            # 强制更新窗口，确保按钮点击事件被处理
            self.root.update()
            
            # 使用更简单的方式打开文件对话框
            file_path = filedialog.askopenfilename(
                title="选择图片",
                filetypes=[("PNG 图片", "*.png"), ("JPG 图片", "*.jpg *.jpeg"), ("所有图片", "*.png *.jpg *.jpeg *.bmp *.gif"), ("所有文件", "*.*")]
            )
            
            if file_path:
                self.image_path = file_path
                self.path_var.set(os.path.basename(file_path))
                self.log(f"已选择图片: {file_path}")
                self.show_image_preview()
                self.process_image()
            else:
                self.log("未选择文件或取消了选择")
        except Exception as e:
            self.log(f"上传图片出错: {e}")
            import traceback
            traceback.print_exc()
    
    def refresh_window_list(self, combo_box):
        """刷新窗口列表"""
        try:
            windows = get_open_windows()
            combo_box['values'] = windows
            self.log("已刷新窗口列表")
        except Exception as e:
            self.log(f"刷新窗口列表时出错: {e}")
            import traceback
            traceback.print_exc()
    
    def update_mode_ui(self):
        """根据选择的模式更新UI"""
        mode = self.draw_mode_var.get()
        self.draw_mode = mode
        
        # 遍历所有控件，找到二值化阈值和轮廓简化的标签
        threshold_label = None
        contour_label = None
        for widget in self.config_frame.winfo_children():
            if isinstance(widget, ttk.Label):
                if widget.cget("text") == "二值化阈值:":
                    threshold_label = widget
                elif widget.cget("text") == "轮廓简化:":
                    contour_label = widget
        
        if mode == "text":
            # 显示文字输入框
            self.text_frame.grid(row=11, column=0, columnspan=3, pady=5)
            # 启用开始按钮
            self.start_btn.config(state='normal')
            
            # 隐藏图像相关配置选项
            if threshold_label:
                threshold_label.grid_forget()
            if contour_label:
                contour_label.grid_forget()
            self.threshold_spin.grid_forget()
            self.contour_spin.grid_forget()
            
            # 隐藏刷新图像按钮
            self.refresh_image_btn.grid_forget()
            
            # 隐藏图片路径标签
            for widget in self.config_frame.winfo_children():
                if isinstance(widget, ttk.Frame) and widget.winfo_children():
                    for child in widget.winfo_children():
                        if isinstance(child, ttk.Label) and child.cget("text") == "图片路径:":
                            widget.grid_forget()
            
            self.log("已切换到文字模式")
        else:
            # 隐藏文字输入框
            self.text_frame.grid_forget()
            # 根据是否有图片启用开始按钮
            if self.image_path:
                self.start_btn.config(state='normal')
            else:
                self.start_btn.config(state='disabled')
            
            # 显示图像相关配置选项
            if threshold_label:
                threshold_label.grid(row=6, column=0, sticky=tk.W, pady=2)
            if contour_label:
                contour_label.grid(row=7, column=0, sticky=tk.W, pady=2)
            self.threshold_spin.grid(row=6, column=1, sticky=tk.W, pady=2, padx=5)
            self.contour_spin.grid(row=7, column=1, sticky=tk.W, pady=2, padx=5)
            
            # 显示刷新图像按钮
            self.refresh_image_btn.grid(row=10, column=0, columnspan=3, pady=5)
            
            # 显示图片路径标签
            for widget in self.config_frame.winfo_children():
                if isinstance(widget, ttk.Frame) and widget.winfo_children():
                    for child in widget.winfo_children():
                        if isinstance(child, ttk.Label) and child.cget("text") == "图片路径:":
                            widget.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
            
            self.log("已切换到画图模式")
    
    def refresh_image(self):
        """重新处理上传的图像"""
        if self.image_path and self.draw_mode == "image":
            self.log("正在重新处理图像...")
            self.process_image()
        else:
            self.log("请先上传图片并选择画图模式")
    
    def detect_screen_resolution(self):
        """检测屏幕分辨率并自动配置参数"""
        try:
            import pyautogui
            screen_width, screen_height = pyautogui.size()
            self.log(f"检测到屏幕分辨率: {screen_width}x{screen_height}")
            
            # 根据屏幕分辨率自动设置缩放比例和字体大小
            base_width, base_height = 1920, 1080
            width_ratio = screen_width / base_width
            height_ratio = screen_height / base_height
            resolution_ratio = min(width_ratio, height_ratio)
            
            # 根据分辨率调整缩放比例和字体大小
            new_scale_factor = max(0.1, 0.1 * resolution_ratio)  # 最小缩放比例为0.1
            new_font_size = int(max(48, 150 * resolution_ratio))  # 最小字体大小为48
            
            # 更新配置变量
            self.scale_factor = new_scale_factor
            self.font_size = new_font_size
            
            # 更新界面上的字体大小值
            if hasattr(self, 'font_size_var'):
                self.font_size_var.set(new_font_size)
            
            self.log(f"根据屏幕分辨率自动配置: 缩放比例={new_scale_factor:.2f}, 字体大小={new_font_size}")
        except Exception as e:
            self.log(f"检测屏幕分辨率时出错: {e}")
            import traceback
            traceback.print_exc()
    
    def generate_text_points(self, text, font_size):
        """生成文字的轮廓点"""
        try:
            # 创建一个临时图像来生成文字轮廓
            import numpy as np
            from PIL import Image, ImageDraw, ImageFont
            
            # 计算文字所需的画布大小
            img = Image.new('L', (1000, 200), 255)
            draw = ImageDraw.Draw(img)
            
            # 尝试使用支持汉字的系统字体
            font = None
            font_paths = [
                "C:/Windows/Fonts/simhei.ttf",  # 黑体
                "C:/Windows/Fonts/simsun.ttc",  # 宋体
                "C:/Windows/Fonts/msyh.ttf",    # 微软雅黑
                "C:/Windows/Fonts/msyhbd.ttf",  # 微软雅黑 Bold
            ]
            
            for font_path in font_paths:
                try:
                    font = ImageFont.truetype(font_path, font_size)
                    break
                except:
                    continue
            
            # 如果没有找到支持汉字的字体，使用默认字体
            if not font:
                font = ImageFont.load_default()
                self.log("警告：未找到支持汉字的字体，可能无法正确显示汉字")
            
            # 获取文字边界框
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            extra_space = font_size // 4  # 根据字体大小动态调整额外空间
            
            img = Image.new('L', (text_width + 40, text_height + extra_space * 2 + 40), 255)
            draw = ImageDraw.Draw(img)
            
            draw.text((20, 20 + extra_space), text, font=font, fill=0)
            
            img_array = np.array(img)
            
            _, binary = cv2.threshold(img_array, 128, 255, cv2.THRESH_BINARY_INV)
            
            contours, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            # 处理轮廓
            points = []
            for cnt in contours:
                if cv2.contourArea(cnt) < 5:
                    continue
                
                approx = cv2.approxPolyDP(cnt, 0.5, True)
                
                for point in approx:
                    x, y = point[0]
                    points.append((x, y))
                
                points.append(('LIFT',))
            
            self.log(f"已生成文字 '{text}' 的轮廓，共 {len([p for p in points if p[0] != 'LIFT'])} 个点")
            return points
        except Exception as e:
            self.log(f"生成文字轮廓时出错: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def show_image_preview(self):
        try:
            img = Image.open(self.image_path)
            img.thumbnail((300, 300), Image.Resampling.LANCZOS)
            self.preview_image = ImageTk.PhotoImage(img)
            
            self.image_canvas.delete("all")
            canvas_width = self.image_canvas.winfo_width()
            canvas_height = self.image_canvas.winfo_height()
            
            if canvas_width <= 1:
                canvas_width = 300
            if canvas_height <= 1:
                canvas_height = 300
            
            x = (canvas_width - self.preview_image.width()) // 2
            y = (canvas_height - self.preview_image.height()) // 2
            
            self.image_canvas.create_image(x, y, anchor=tk.NW, image=self.preview_image)
        except Exception as e:
            self.log(f"预览图片失败: {e}")
            
    def clear_image(self):
        self.image_path = ""
        self.path_var.set("未选择图片")
        self.image_canvas.delete("all")
        self.points = []
        self.start_btn.config(state='disabled')
        self.log("已清除图片")
        
    def process_image(self):
        if not self.image_path:
            return
            
        self.log("正在处理图片...")
        
        try:
            pil_img = Image.open(self.image_path).convert('L')
            
            # 应用缩放比例
            width, height = pil_img.size
            new_width = int(width * self.scale_factor)
            new_height = int(height * self.scale_factor)
            pil_img = pil_img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            img = np.array(pil_img)
            
            threshold_value = self.threshold
            _, binary = cv2.threshold(img, threshold_value, 255, cv2.THRESH_BINARY_INV)
            
            contours, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            self.points = []
            total_pixels = 0
            
            contour_epsilon = self.contour_epsilon
            
            for cnt in contours:
                if cv2.contourArea(cnt) < 5:
                    continue
                    
                approx = cv2.approxPolyDP(cnt, contour_epsilon, True)
                
                for point in approx:
                    x, y = point[0]
                    self.points.append((x, y))
                    total_pixels += 1
                
                self.points.append(('LIFT', 0, 0))
            
            if total_pixels == 0:
                self.log("警告：未检测到任何线条，请调整阈值")
                return
                
            self.log(f"检测到 {len(contours)} 个轮廓区域")
            self.log(f"共生成 {total_pixels} 个有效坐标点")
            self.start_btn.config(state='normal')
            
        except Exception as e:
            self.log(f"处理图片失败: {e}")
            
    def start_drawing(self):
        # 根据模式准备点集
        if self.draw_mode == "text":
            # 生成文字轮廓点
            text = self.text_var.get()
            font_size = self.font_size_var.get()
            self.points = self.generate_text_points(text, font_size)
            if not self.points:
                self.log("无法生成文字轮廓，请检查文字内容")
                return
        else:
            # 确保有图片
            if not self.image_path:
                self.log("请先上传图片")
                return
            
            if not self.points:
                self.log("请先处理图片")
                return
        
        self.is_drawing = True
        self.start_btn.config(state='disabled')
        self.stop_btn.config(state='normal')
        
        # 隐藏预览窗口（如果存在）
        
        # 在单独的线程中运行绘制逻辑
        draw_thread = threading.Thread(target=self._draw_thread)
        draw_thread.daemon = True
        draw_thread.start()
        
    def _draw_thread(self):
        """绘制线程函数"""
        global draw_stopped, is_drawing, start_key_pressed, stop_key_pressed
        draw_stopped = False
        is_drawing = True
        start_key_pressed = False
        stop_key_pressed = False
        
        self.log("请将鼠标移动到绘图软件的画布左上角")
        self.log(f"按 {self.start_key.upper()} 开始绘制")
        self.log(f"按 {self.stop_key.upper()} 停止绘制")
        
        screen_width, screen_height = pyautogui.size()
        start_key = self.start_key
        stop_key = self.stop_key
        mouse_btn = self.mouse_button
        
        def move_mouse(x, y):
            win32api.SetCursorPos((x, y))
        
        def mouse_down():
            if mouse_btn == 'left':
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            else:
                win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
        
        def mouse_up():
            if mouse_btn == 'left':
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            else:
                win32api.mouse_event(win32con.MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
        
        def mouse_drag(x, y):
            win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, 
                                x * 65535 // screen_width, y * 65535 // screen_height, 0, 0)
        
        # 按键映射
        key_mappings = {
            'f9': pynput_keyboard.Key.f9,
            'esc': pynput_keyboard.Key.esc,
            'f10': pynput_keyboard.Key.f10,
            'f11': pynput_keyboard.Key.f11,
            'f12': pynput_keyboard.Key.f12
        }
        
        # 获取对应的按键对象
        def get_key_object(key_str):
            if key_str in key_mappings:
                return key_mappings[key_str]
            elif len(key_str) == 1:
                return key_str.lower()
            return None
        
        start_key_obj = get_key_object(start_key)
        stop_key_obj = get_key_object(stop_key)
        
        # 定义键盘监听器
        def on_press(key):
            global start_key_pressed, stop_key_pressed, draw_stopped
            try:
                if key == start_key_obj:
                    start_key_pressed = True
                elif key == stop_key_obj:
                    stop_key_pressed = True
                    draw_stopped = True
                    self.log("已通过快捷键停止绘制")
            except Exception as e:
                pass
        
        # 启动键盘监听器
        listener = pynput_keyboard.Listener(on_press=on_press)
        listener.start()
        
        # 等待用户按下开始键
        self.log("等待开始键...")
        while not start_key_pressed and not draw_stopped:
            time.sleep(0.1)
        
        if draw_stopped:
            self.log("已取消绘制")
            listener.stop()
            self._update_gui_after_drawing()
            return
        
        # 获取目标窗口焦点
        def find_window(title):
            """查找并返回窗口句柄"""
            window_hwnd = None
            
            def enum_windows_callback(hwnd, extra):
                nonlocal window_hwnd
                window_title = win32gui.GetWindowText(hwnd)
                if title in window_title:
                    window_hwnd = hwnd
                    return False
                return True
            
            win32gui.EnumWindows(enum_windows_callback, None)
            return window_hwnd
        
        # 查找目标窗口
        window_hwnd = find_window(self.window_title)
        if window_hwnd:
            # 激活窗口
            win32gui.SetForegroundWindow(window_hwnd)
            # 等待窗口激活
            time.sleep(0.5)
            self.log(f"已激活窗口: {self.window_title}")
        else:
            self.log(f"警告：未找到窗口 '{self.window_title}'，将在当前活动窗口绘制")
        
        current_x, current_y = pyautogui.position()
        self.log(f"已锁定起始坐标: X={current_x}, Y={current_y}")
        
        try:
            is_pen_down = False
            
            first_point = None
            for p in self.points:
                if p[0] != 'LIFT':
                    first_point = p
                    break
            
            if first_point:
                fx, fy = first_point
                tx = int(current_x + fx * self.scale_factor)
                ty = int(current_y + fy * self.scale_factor)
                
                if 0 <= tx < screen_width and 0 <= ty < screen_height:
                    move_mouse(tx, ty)
                else:
                    self.log(f"警告：起始点 ({tx}, {ty}) 超出屏幕范围")
                    listener.stop()
                    self._update_gui_after_drawing()
                    return
            
            target_points = []
            for pt in self.points:
                if pt[0] != 'LIFT':
                    x, y = pt
                    target_x = int(current_x + x * self.scale_factor)
                    target_y = int(current_y + y * self.scale_factor)
                    if 0 <= target_x < screen_width and 0 <= target_y < screen_height:
                        target_points.append((target_x, target_y))
                    else:
                        target_points.append(None)
                else:
                    target_points.append('LIFT')
            
            self.log("开始绘制...")
            
            for i, target in enumerate(target_points):
                if draw_stopped:
                    self.log("已停止绘制")
                    if is_pen_down:
                        mouse_up()
                    listener.stop()
                    self._update_gui_after_drawing()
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
                    time.sleep(self.draw_speed)
                
                if i % 200 == 0:
                    self.log(f"绘制进度: {i}/{len(target_points)}")
            
            if is_pen_down:
                mouse_up()
                
            self.log("绘制完成！")
            
        except Exception as e:
            self.log(f"绘制出错: {e}")
        finally:
            listener.stop()
            self._update_gui_after_drawing()
            
    def _update_gui_after_drawing(self):
        """更新 GUI 状态（必须在主线程中执行）"""
        def update():
            global is_drawing
            is_drawing = False
            self.is_drawing = False
            self.start_btn.config(state='normal')
            self.stop_btn.config(state='disabled')
        
        # 使用 after 方法在主线程中执行 GUI 更新
        self.root.after(0, update)
            
    def stop_drawing(self):
        global draw_stopped
        draw_stopped = True
        self.log("正在停止绘制...")
        
    def clear_log(self):
        self.log_text.delete(1.0, tk.END)
        
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        
def main():
    root = tk.Tk()
    app = DrawApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
