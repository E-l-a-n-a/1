import pygame
import queue
import random
import sys
import threading
import tkinter as tk

pygame.init()

WIDTH, HEIGHT = 1280, 720
fps = 60

font = pygame.font.Font(pygame.font.get_default_font(), 18)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()

class TkInputWindow(tk.Tk):
    def __init__(self, title_text, btn_text, input_queue, stop_event):
        super().__init__()
        self.title(title_text)
        self.entry = tk.Entry(self, width=35)
        self.entry.pack(pady=10)
        self.btn = tk.Button(self, text=btn_text, command=self.save_input)
        self.btn.pack(pady=5)
        self.geometry("300x100")
        self.input_queue = input_queue
        self.stop_event = stop_event
        self.after(200, self.check_stop)  # 每200ms检查一次

    def check_stop(self):
        if self.stop_event.is_set():
            self.quit()
            self.destroy()
            return
        self.after(200, self.check_stop)
        
    def save_input(self):
        try:
            text = self.entry.get()
            self.input_queue.put(text)
            self.entry.delete(0, tk.END)
        except ValueError:
            pass

class Body:
    _counter = 0
    def __init__(self, pos, size, color, alpha=128):
        Body._counter += 1
        self.id = Body._counter
        left_x, up_y = pos
        self.width, self.height = size
        self.rect = pygame.Rect((left_x, up_y, self.width, self.height))
        self.color = color
        self.alpha = alpha
        self.selected = False          # 是否被鼠标按住
        self.drag_offset = (0, 0)      # 鼠标相对于矩形左上角的偏移量
        self.text = None
    
    def draw(self, surface):
        temp_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        temp_surf.fill((*self.color, self.alpha))
        surface.blit(temp_surf, (self.rect.x, self.rect.y))
        
        if self.text:
            text_surf = font.render(self.text, True, (20, 20, 20))
            text_rect = text_surf.get_rect(center=(self.rect.centerx, self.rect.centery))
            surface.blit(text_surf, text_rect)   

    def is_point_inside(self, point):
        """判断点是否在矩形内"""
        return self.rect.collidepoint(point)

    def start_drag(self, mouse_pos):
        self.selected = True
        # 记录鼠标按下点相对于矩形左上角的偏移
        self.drag_offset = (mouse_pos[0] - self.rect.x, mouse_pos[1] - self.rect.y)

    def drag(self, mouse_pos):
        if self.selected:
            new_x = mouse_pos[0] - self.drag_offset[0]
            new_y = mouse_pos[1] - self.drag_offset[1]
            # 限制边界，不要移出窗口
            new_x = max(0, min(WIDTH - self.rect.width, new_x))
            new_y = max(0, min(HEIGHT - self.rect.height, new_y))
            self.rect.x = new_x
            self.rect.y = new_y
    
    def add_text(self, text):
        self.text = text

    def stop_drag(self):
        self.selected = False

class PygameApp:
    def __init__(self):
        self.bodies = []
        self.dragging_rect = None
        self.selected_id = None
        self.last_click_pos = None
        self.running = True
        self.input_queue = queue.Queue()
        # 启动 Tkinter 线程时传入退出事件
        self.stop_event = threading.Event()
        self.tk_thread = threading.Thread(target=self.start_tk_window, args=("输入", "确定"))
        self.tk_thread.start()

    def quit(self):
        self.running = False
        self.stop_event.set()   # 通知 Tkinter 窗口关闭
        self.tk_thread.join(timeout=2)

    def start_tk_window(self, title_text, btn_text):
        """在子线程中运行 Tkinter 窗口"""
        root = TkInputWindow(title_text, btn_text, self.input_queue, self.stop_event)
        root.mainloop()

pygameapp = PygameApp()
while pygameapp.running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygameapp.running = False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                pygameapp.last_click_pos = event.pos
        
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 2:
            mouse_pos = pygame.mouse.get_pos()
            # 从后向前遍历，让最上方的矩形被选中
            for body in reversed(pygameapp.bodies):
                if body.is_point_inside(mouse_pos):
                    pygameapp.selected_id = body.id

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mouse_pos = pygame.mouse.get_pos()
            # 从后向前遍历，让最上方的矩形被选中
            for body in reversed(pygameapp.bodies):
                if body.is_point_inside(mouse_pos):
                    body.start_drag(mouse_pos)
                    pygameapp.dragging_rect = body
                    break
        # 左键抬起 → 停止拖拽
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if pygameapp.dragging_rect:
                pygameapp.dragging_rect.stop_drag()
                pygameapp.dragging_rect = None
        # 鼠标移动 → 如果正在拖拽，则移动矩形
        elif event.type == pygame.MOUSEMOTION:
            if pygameapp.dragging_rect:
                pygameapp.dragging_rect.drag(pygame.mouse.get_pos())
    
    while not pygameapp.input_queue.empty():
        try:
            temp_str = pygameapp.input_queue.get_nowait()
            
            if ':' not in temp_str:
                print("命令格式错误，应包含冒号 (例如 int:100 200 或 text:Hello)")
                continue
            mode, content = temp_str.split(':', 1)
            
            if mode == 'int':
                parts = content.split()
                if len(parts) != 2:
                    raise ValueError("需要两个整数，以空格分隔")
                width, height = int(parts[0]), int(parts[1])
                if width <= 0 or height <= 0:
                    raise ValueError("尺寸必须为正整数")
                if not pygameapp.last_click_pos:
                    print("没有可用的鼠标位置，请先右键点击")
                    continue
                pos = pygameapp.last_click_pos
                pygameapp.last_click_pos = None
                color = (random.randint(0,255), random.randint(0,255), random.randint(0,255))
                alpha = random.randint(64,192)
                pygameapp.bodies.append(Body(pos, (width, height), color, alpha))
                print(f"已创建矩形：位置 {pos}，尺寸 {width}x{height}")
            
            elif mode == 'text':
                for body in pygameapp.bodies:
                    if body.id == pygameapp.selected_id:
                        body.add_text(content)
                
        except ValueError as e:
            print(f"输入无效: {e}")
        except Exception as e:
            print(f"未知错误: {e}")
	
    screen.fill((0,0,0))
    for body in pygameapp.bodies:
        body.draw(screen)
    pygame.display.flip()
    clock.tick(fps)

pygame.quit()
pygameapp.tk_thread.join(timeout=1)
sys.exit()