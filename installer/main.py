"""مثبّت نظام سجل المتجر — واجهة Tkinter عربية.

تشغيل الملف مباشرة يفتح معالج التثبيت أول مرة، ثم لوحة تحكم
لتشغيل الخادم وإيقافه وفتح المتصفح على رابط الشبكة المحلية.
"""
from __future__ import annotations

import contextlib
import os
import socket
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from common.db import Database
from common.employees import create_employee_record
from common.errors import ServiceError
from common.validators import validate_password
from webapp import create_app
from webapp.settings import (
    default_db_path,
    lan_ip,
    load_settings,
    save_settings,
)

APP_TITLE = "نظام سجل المتجر"
REGISTRY = "مديرية الشركات في حلب"

NAVY = "#0d2a4a"
NAVY_LIGHT = "#17456f"
GOLD = "#c9a227"
BG = "#f2f5fa"
CARD = "#ffffff"
LINE = "#dfe6ef"
INK = "#13233c"
MUTED = "#64748b"
DANGER = "#b91c1c"
OK = "#15803d"

FONT = "Segoe UI"


def ui_font(size: int = 11, bold: bool = False) -> tuple:
    return (FONT, size, "bold" if bold else "normal")


class InstallerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("860x680")
        self.minsize(780, 620)
        self.configure(bg=BG)
        self.option_add("*Font", ui_font(11))
        self.update_idletasks()
        x = max(0, (self.winfo_screenwidth() - 860) // 2)
        y = max(0, (self.winfo_screenheight() - 680) // 2)
        self.geometry(f"+{x}+{y}")

        self.settings = load_settings()
        self.server = None
        self.server_thread: threading.Thread | None = None
        self.server_app = None

        self._build_styles()
        self._build_shell()
        if self.settings.get("installed"):
            self._show_control()
            self.after(500, self.start_server)
        else:
            self._show_setup()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ----------------------------------------------------------- styling
    def _build_styles(self) -> None:
        style = ttk.Style(self)
        with contextlib.suppress(tk.TclError):
            style.theme_use("clam")
        style.configure("Gold.TButton", font=ui_font(11, True), padding=(18, 10))
        style.configure("Ghost.TButton", font=ui_font(11), padding=(18, 10))

    def _build_shell(self) -> None:
        header = tk.Frame(self, bg=NAVY, height=108)
        header.pack(fill="x")
        header.pack_propagate(False)

        inner = tk.Frame(header, bg=NAVY)
        inner.pack(fill="both", expand=True, padx=28, pady=16)

        emblem = tk.Label(inner, text="س", bg=GOLD, fg="#102a47",
                          font=ui_font(24, True), width=3, height=1)
        emblem.pack(side="right", padx=(0, 16))

        titles = tk.Frame(inner, bg=NAVY)
        titles.pack(side="right", anchor="w")
        tk.Label(titles, text=APP_TITLE, bg=NAVY, fg="#ffffff",
                 font=ui_font(19, True), anchor="e").pack(anchor="e")
        tk.Label(titles, text=REGISTRY, bg=NAVY, fg="#b9c8dc",
                 font=ui_font(10), anchor="e").pack(anchor="e")

        self.header_status = tk.Label(inner, text="", bg=NAVY, fg="#8fd3a8",
                                      font=ui_font(10, True))
        self.header_status.pack(side="left", anchor="w")

        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=28, pady=22)

        self.footer = tk.Label(self, text="", bg=BG, fg=MUTED, font=ui_font(9), anchor="e")
        self.footer.pack(fill="x", padx=28, pady=(0, 14))

    def _clear_body(self) -> None:
        for child in self.body.winfo_children():
            child.destroy()

    def _card(self, parent, **pack) -> tk.Frame:
        card = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        card.pack(fill="both", expand=True, **pack)
        return card

    def _field(self, parent, label: str, show: str | None = None, width: int = 42) -> tk.Entry:
        frame = tk.Frame(parent, bg=CARD)
        frame.pack(fill="x", pady=(0, 12))
        tk.Label(frame, text=label, bg=CARD, fg="#3c5470",
                 font=ui_font(10, True), anchor="e").pack(fill="x")
        entry = tk.Entry(frame, font=ui_font(11), relief="flat",
                         highlightthickness=1, highlightbackground=LINE,
                         highlightcolor=NAVY, show=show or "", width=width)
        entry.pack(fill="x", ipady=7, pady=(4, 0))
        return entry

    # ------------------------------------------------------------ setup
    def _show_setup(self) -> None:
        if getattr(self, "server", None) is not None:
            self.stop_server()
        self._clear_body()
        self.header_status.config(text="")

        card = self._card(self.body)
        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="both", expand=True, padx=32, pady=26)

        tk.Label(inner, text="تثبيت النظام", bg=CARD, fg=NAVY,
                 font=ui_font(20, True), anchor="e").pack(fill="x")
        tk.Label(inner, text="أنشئ قاعدة البيانات وحساب المدير أول مرة — ثم يعمل النظام من المتصفح.",
                 bg=CARD, fg=MUTED, font=ui_font(10), anchor="e").pack(fill="x", pady=(2, 18))

        grid = tk.Frame(inner, bg=CARD)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        left = tk.Frame(grid, bg=CARD)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        right = tk.Frame(grid, bg=CARD)
        right.grid(row=0, column=1, sticky="nsew")

        tk.Label(left, text="قاعدة البيانات", bg=CARD, fg=GOLD,
                 font=ui_font(11, True), anchor="e").pack(fill="x", pady=(0, 6))
        self.db_path = tk.StringVar(value=str(self.settings.get("db_path") or default_db_path()))
        db_row = tk.Frame(left, bg=CARD)
        db_row.pack(fill="x")
        self.db_entry = tk.Entry(db_row, textvariable=self.db_path, font=ui_font(10),
                                 relief="flat", highlightthickness=1,
                                 highlightbackground=LINE, highlightcolor=NAVY)
        self.db_entry.pack(side="right", fill="x", expand=True, ipady=7)
        tk.Button(db_row, text="اختيار", command=self._browse_db, bg="#eef3fa",
                  fg=NAVY, relief="flat", font=ui_font(10, True),
                  activebackground="#e0ebf7", cursor="hand2", padx=14, pady=6).pack(side="left", padx=(8, 0))

        tk.Label(left, text="منفذ الخادم", bg=CARD, fg=GOLD,
                 font=ui_font(11, True), anchor="e").pack(fill="x", pady=(16, 6))
        self.port = tk.StringVar(value=str(self.settings.get("port", 5000)))
        tk.Entry(left, textvariable=self.port, font=ui_font(11), relief="flat",
                 highlightthickness=1, highlightbackground=LINE,
                 highlightcolor=NAVY).pack(fill="x", ipady=7)

        tk.Label(right, text="حساب المدير", bg=CARD, fg=GOLD,
                 font=ui_font(11, True), anchor="e").pack(fill="x", pady=(0, 6))
        self.admin_name = self._field(right, "الاسم الثلاثي")
        self.admin_user = self._field(right, "اسم الدخول")
        self.admin_pass = self._field(right, "كلمة المرور", show="●")
        self.admin_pass2 = self._field(right, "تأكيد كلمة المرور", show="●")

        actions = tk.Frame(inner, bg=CARD)
        actions.pack(fill="x", pady=(18, 0))
        tk.Button(actions, text="تثبيت وبدء التشغيل", command=self._install,
                  bg=NAVY, fg="#ffffff", activebackground=NAVY_LIGHT,
                  relief="flat", font=ui_font(12, True), cursor="hand2",
                  padx=34, pady=11).pack(side="right")
        tk.Label(actions, text="8 أحرف على الأقل وتحتوي حرفًا ورقمًا",
                 bg=CARD, fg=MUTED, font=ui_font(9)).pack(side="left")

        self.footer.config(text="سيُنشأ ملف قاعدة البيانات ومفتاح جلسة عشوائي تلقائيًا.")

    def _browse_db(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self, title="اختر مكان قاعدة البيانات",
            defaultextension=".db", initialfile="sejel.db",
            filetypes=[("SQLite database", "*.db")],
        )
        if path:
            self.db_path.set(path)

    def _install(self) -> None:
        db_path = Path(self.db_path.get().strip())
        username = self.admin_user.get().strip()
        full_name = self.admin_name.get().strip()
        password = self.admin_pass.get()
        confirm = self.admin_pass2.get()
        port_text = self.port.get().strip()

        if not str(db_path) or db_path.parent == Path(""):
            messagebox.showerror("تحقق", "اختر مسارًا صالحًا لقاعدة البيانات.", parent=self)
            return
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            messagebox.showerror("تحقق", "تعذّر إنشاء مجلد قاعدة البيانات.", parent=self)
            return
        if len(username) < 3 or len(full_name) < 3:
            messagebox.showerror("تحقق", "اسم الدخول والاسم الثلاثي 3 أحرف على الأقل.", parent=self)
            return
        errors = validate_password(password)
        if errors:
            messagebox.showerror("تحقق", "\n".join(errors), parent=self)
            return
        if password != confirm:
            messagebox.showerror("تحقق", "تأكيد كلمة المرور غير مطابق.", parent=self)
            return
        try:
            port = int(port_text)
            if not 1024 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showerror("تحقق", "المنفذ يجب أن يكون رقمًا بين 1024 و65535.", parent=self)
            return

        try:
            db = Database(db_path)
            db.open(create=True)
            if db.scalar("SELECT COUNT(*) FROM employees") == 0:
                create_employee_record(
                    db,
                    {"username": username, "full_name": full_name,
                     "role": "manager", "password": password},
                    None,
                    socket.gethostname() or "PC",
                    "المثبّت",
                )
            db.close()
        except ServiceError as exc:
            messagebox.showerror("فشل التثبيت", exc.message, parent=self)
            return
        except Exception as exc:  # noqa: BLE001 — نعرض سبب الفشل للمستخدم
            messagebox.showerror("فشل التثبيت", f"تعذّر إنشاء قاعدة البيانات:\n{exc}", parent=self)
            return

        self.settings.update({"db_path": str(db_path), "port": port, "installed": True})
        save_settings(self.settings)
        self._show_control()
        self.after(300, self.start_server)
        messagebox.showinfo(
            "تم التثبيت",
            "تم إنشاء قاعدة البيانات وحساب المدير.\nسيُفتح المتصفح على رابط النظام.",
            parent=self,
        )

    # ----------------------------------------------------------- control
    def _show_control(self) -> None:
        self._clear_body()
        card = self._card(self.body)
        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="both", expand=True, padx=32, pady=24)

        top = tk.Frame(inner, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text="لوحة التحكم", bg=CARD, fg=NAVY,
                 font=ui_font(19, True), anchor="e").pack(side="right")
        self.status_label = tk.Label(top, text="● متوقف", bg=CARD, fg=DANGER,
                                     font=ui_font(11, True))
        self.status_label.pack(side="left")

        tk.Label(inner, text="شغّل الخادم ثم افتح الرابط من أي متصفح على أجهزة الشبكة المحلية.",
                 bg=CARD, fg=MUTED, font=ui_font(10), anchor="e").pack(fill="x", pady=(2, 18))

        urls = tk.Frame(inner, bg=CARD)
        urls.pack(fill="x")
        self.url_local = self._url_row(urls, "على هذا الجهاز", f"http://127.0.0.1:{self.settings['port']}/")
        self.url_lan = self._url_row(urls, "على الشبكة المحلية", f"http://{lan_ip()}:{self.settings['port']}/")

        buttons = tk.Frame(inner, bg=CARD)
        buttons.pack(fill="x", pady=(20, 14))
        self.start_btn = tk.Button(buttons, text="تشغيل الخادم", command=self.start_server,
                                   bg=NAVY, fg="#ffffff", activebackground=NAVY_LIGHT,
                                   relief="flat", font=ui_font(11, True),
                                   cursor="hand2", padx=26, pady=9)
        self.start_btn.pack(side="right", padx=(0, 8))
        self.stop_btn = tk.Button(buttons, text="إيقاف", command=self.stop_server,
                                  bg="#fee2e2", fg=DANGER, activebackground="#fecaca",
                                  relief="flat", font=ui_font(11, True),
                                  cursor="hand2", padx=22, pady=9, state="disabled")
        self.stop_btn.pack(side="right", padx=8)
        tk.Button(buttons, text="فتح المتصفح", command=self.open_browser,
                  bg="#eef3fa", fg=NAVY, activebackground="#e0ebf7",
                  relief="flat", font=ui_font(11, True), cursor="hand2",
                  padx=22, pady=9).pack(side="right", padx=8)
        tk.Button(buttons, text="الإعدادات", command=self._show_setup,
                  bg="#eef3fa", fg=NAVY, activebackground="#e0ebf7",
                  relief="flat", font=ui_font(10), cursor="hand2",
                  padx=16, pady=9).pack(side="left")
        tk.Button(buttons, text="مجلد قاعدة البيانات", command=self.open_data_dir,
                  bg="#eef3fa", fg=NAVY, activebackground="#e0ebf7",
                  relief="flat", font=ui_font(10), cursor="hand2",
                  padx=16, pady=9).pack(side="left")

        log_card = tk.Frame(inner, bg="#f8fafc", highlightbackground=LINE, highlightthickness=1)
        log_card.pack(fill="both", expand=True, pady=(8, 0))
        tk.Label(log_card, text="سجل التشغيل", bg="#f8fafc", fg=MUTED,
                 font=ui_font(9, True), anchor="e").pack(fill="x", padx=12, pady=(8, 0))
        self.log = scrolledtext.ScrolledText(log_card, height=9, font=("Consolas", 9),
                                             bg="#f8fafc", fg="#475569", relief="flat",
                                             padx=10, pady=8, state="disabled")
        self.log.pack(fill="both", expand=True, padx=10, pady=(2, 10))

        self.footer.config(
            text=f"قاعدة البيانات: {self.settings['db_path']} — المنفذ {self.settings['port']} — برمجة: م. عبدالله المبارك / داتا سكوب"
        )
        self._log("النظام جاهز. اضغط «تشغيل الخادم» لبدء العمل.")

    def _url_row(self, parent, label: str, url: str) -> tk.Entry:
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x", pady=(0, 8))
        tk.Label(row, text=label, bg=CARD, fg=MUTED, font=ui_font(10),
                 width=18, anchor="e").pack(side="right")
        entry = tk.Entry(row, font=("Consolas", 11), relief="flat",
                         highlightthickness=1, highlightbackground=LINE)
        entry.insert(0, url)
        entry.configure(state="readonly")
        entry.pack(side="right", fill="x", expand=True, ipady=8, padx=(8, 0))
        tk.Button(row, text="نسخ", command=lambda: self._copy(url),
                  bg="#eef3fa", fg=NAVY, activebackground="#e0ebf7", relief="flat",
                  font=ui_font(9, True), cursor="hand2", padx=12, pady=4).pack(side="left", padx=(8, 0))
        return entry

    def _copy(self, text: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self._log("تم نسخ الرابط إلى الحافظة.")

    def _log(self, message: str) -> None:
        if not hasattr(self, "log"):
            return
        self.log.configure(state="normal")
        self.log.insert("end", message + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start_server(self) -> None:
        if self.server is not None:
            return
        try:
            self.server_app = create_app({
                "db_path": self.settings["db_path"],
                "port": self.settings["port"],
            })
            from werkzeug.serving import make_server

            self.server = make_server("0.0.0.0", int(self.settings["port"]),
                                      self.server_app, threaded=True)
        except OSError as exc:
            self.server = None
            self._log(f"تعذّر تشغيل الخادم: {exc}")
            messagebox.showerror(
                "المنفذ مشغول",
                f"تعذّر تشغيل الخادم على المنفذ {self.settings['port']}.\n"
                "أغلق البرنامج الآخر أو غيّر المنفذ من ملف الإعداد.",
                parent=self,
            )
            return

        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_label.config(text="● يعمل", fg=OK)
        self.header_status.config(text="الخادم يعمل")
        self._log(f"يعمل الخادم على المنفذ {self.settings['port']}")
        self.after(600, self.open_browser)

    def stop_server(self) -> None:
        if self.server is None:
            return
        server, self.server = self.server, None
        threading.Thread(target=server.shutdown, daemon=True).start()
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status_label.config(text="● متوقف", fg=DANGER)
        self.header_status.config(text="")
        self._log("تم إيقاف الخادم.")

    def open_browser(self) -> None:
        if self.server is None:
            messagebox.showinfo("المتصفح", "شغّل الخادم أولًا.", parent=self)
            return
        webbrowser.open(f"http://127.0.0.1:{self.settings['port']}/")
        self._log("فُتح المتصفح على رابط النظام.")

    def open_data_dir(self) -> None:
        path = Path(self.settings["db_path"]).parent
        try:
            path.mkdir(parents=True, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(str(path))  # type: ignore[attr-defined]
            else:
                import subprocess

                subprocess.Popen(["xdg-open", str(path)])
        except Exception as exc:  # noqa: BLE001 — نعرض سبب الفشل للمستخدم
            messagebox.showerror("فتح المجلد", str(exc), parent=self)

    def _on_close(self) -> None:
        if self.server is not None:
            self.stop_server()
        self.after(200, self.destroy)


def main() -> int:
    if "--smoke" in sys.argv:
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app(
                {"db_path": os.path.join(temp_dir, "smoke.db"), "secret_key": "smoke"},
                testing=True,
            )
            client = app.test_client()
            status = client.get("/login").status_code
            if status != 200:
                raise SystemExit(f"login page returned {status}")
        root = tk.Tk()
        root.withdraw()
        root.update()
        root.destroy()
        return 0

    app = InstallerApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
