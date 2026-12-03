import tkinter as tk
from PIL import ImageGrab
import time

r = tk.Tk()
r.geometry("560x260+80+80")
r.configure(bg="#0e1512")
r.attributes("-topmost", True)
tk.Label(r, text="الفخم الصغير — رفيق المذاكرة", bg="#0e1512", fg="#4ade80",
         font=("Segoe UI", 22, "bold")).pack(pady=(18, 6))
tk.Label(r, text="هلا! أنا الفخم الصغير. اضغط علي وقل لي وش تبي.",
         bg="#0e1512", fg="white", font=("Segoe UI", 16)).pack()
tk.Label(r, text="مؤقت 25 دقيقة • إحصائيات • إعدادات", bg="#0e1512",
         fg="#8a9a92", font=("Segoe UI", 14)).pack(pady=6)
tk.Button(r, text="ابدأ مؤقت مذاكرة", bg="#16231d", fg="#4ade80",
          font=("Segoe UI", 13, "bold"), relief="flat", padx=14, pady=6).pack(pady=8)
r.update()
r.lift()
r.focus_force()
time.sleep(1.2)
r.update()
print("viewable", r.winfo_viewable(), r.winfo_ismapped(), r.winfo_geometry())
x, y = r.winfo_rootx(), r.winfo_rooty()
w, h = r.winfo_width(), r.winfo_height()
ImageGrab.grab(bbox=(x, y, x + w, y + h)).save("docs/arabic-test.png")
print("saved", w, h, "tk", tk.TkVersion)
r.destroy()
