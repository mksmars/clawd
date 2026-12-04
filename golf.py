import tkinter as tk

from platforms import make_overlay, user32
from sprites import KEY


class GolfFlag:
    W, H = 96, 128
    BASE = (48, 110)

    def __init__(self, pet):
        self.pet = pet
        self.win = tk.Toplevel(pet.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True, "-transparentcolor", KEY)
        self.win.config(bg=KEY)
        self.cv = tk.Canvas(
            self.win, width=self.W, height=self.H, bg=KEY, highlightthickness=0
        )
        self.cv.pack()
        self.win.update_idletasks()
        self.hwnd = user32.GetParent(self.win.winfo_id())
        make_overlay(self.hwnd)
        self.draw()

    def draw(self):
        cv = self.cv
        cv.delete("all")
        cv.create_oval(30, 112, 66, 124, fill="#000000", outline="")
        cv.create_oval(36, 104, 60, 116, fill="#0A0A10", outline="#3A3A4A", width=2)
        cv.create_rectangle(46, 18, 49, 108, fill="#D9D9E3", outline="")
        cv.create_rectangle(46, 18, 47, 108, fill="#FFFFFF", outline="")
        cv.create_polygon(49, 18, 82, 28, 49, 38, fill="#F2545B", outline="")
        cv.create_polygon(49, 24, 70, 28, 49, 32, fill="#FFFFFF", outline="")
        cv.create_rectangle(45, 16, 50, 19, fill="#F2C14E", outline="")

    def set_target(self, fx, fy):
        x = int(fx - self.BASE[0])
        y = int(fy - self.BASE[1])
        self.win.geometry(f"{self.W}x{self.H}+{x}+{y}")

    def destroy(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass
