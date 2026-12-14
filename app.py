import os
import sys
import tempfile
import tkinter as tk
import webbrowser
from math import cos, radians, sin
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from pypdf.errors import PdfReadError
from tkinterdnd2 import DND_FILES, TkinterDnD

from localization import EditorError, translate
from pdf_engine import FONT_ASSETS, Editor, pdf

ROOT = Path(__file__).resolve().parent
TESSDATA = ROOT / "tessdata"
if not getattr(sys, "frozen", False):
    TESSDATA = Path(os.environ.get("TESSDATA_PREFIX", TESSDATA))
PAPER = "#ffffff"
SURFACE = "#f8f9fc"
CANVAS = "#ebedf3"
BORDER = "#e0e4ed"
INK = "#192338"
MUTED = "#53617a"
ACCENT = "#4636d8"
TINT = "#eeecff"
UI_FONT = "Segoe UI" if sys.platform == "win32" else "TkDefaultFont"
APP_VERSION = "0.2.4"
DROP_BASE = "#F3F6FC"
DROP_BLUE = "#3157E5"
DROP_BORDER = "#B6C7EB"
DROP_ACTIVE = "#F1F6FF"


class Application:
    def __init__(self, root):
        self.root = root
        self.language = tk.StringVar(value="PL")
        self.localized = []
        self.status_message = ("", {})
        self.editor = None
        self.path = None
        self.number = 0
        self.selection = None
        self.graphic_selection = None
        self.drag_start = None
        self.fragment_boxes = {}
        self.scale = 1.0
        self.fit = True
        self.resize_job = None
        self.image = None
        self.previews = {}
        self.dirty = False
        self.drop_active = False
        root.title("PDF Editor")
        root.geometry("1230x810")
        root.minsize(910, 600)
        root.configure(background=CANVAS)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.configure_styles()

        header = tk.Frame(root, bg=PAPER, padx=22, pady=11)
        header.pack(fill="x")
        brand = tk.Canvas(header, width=34, height=34, bg=PAPER, highlightthickness=0)
        brand.pack(side="left", padx=(0, 10))
        self.document_mark(brand, 17, 17, compact=True)
        self.label(header, "PDF Editor", 15, bold=True).pack(side="left")
        self.rule(root)
        self.button(header, "O programie", command=self.about).pack(side="right")
        languages = ttk.Combobox(
            header,
            textvariable=self.language,
            values=("PL", "EN"),
            width=4,
            state="readonly",
        )
        languages.pack(side="right", padx=(0, 8))
        languages.bind("<<ComboboxSelected>>", self.change_language)
        self.header_open = self.button(header, "Otwórz PDF…", command=self.open)
        self.document_actions = tk.Frame(header, bg=PAPER)
        self.save_button = self.button(
            self.document_actions,
            "Zapisz kopię",
            style="Accent.TButton",
            command=self.save,
        )
        self.save_button.pack(side="right")
        self.filename = tk.StringVar()
        self.filename_label = self.label(
            header, self.filename, 10, color=MUTED, wrap=330
        )

        self.welcome = tk.Canvas(root, bg=DROP_BASE, highlightthickness=0)
        self.welcome.pack(fill="both", expand=True)
        with pdf.open(ROOT / "assets" / "drop-artwork.svg") as artwork:
            pixmap = artwork[0].get_pixmap(alpha=True)
            self.drop_artwork = tk.PhotoImage(data=pixmap.tobytes("png"), format="PNG")
            thumbnail = artwork[0].get_pixmap(
                matrix=pdf.Matrix(210 / 330, 210 / 330), alpha=True
            )
            self.about_artwork = tk.PhotoImage(
                data=thumbnail.tobytes("png"), format="PNG"
            )
        self.configure_drop_button()
        self.open_button = self.button(
            self.welcome,
            "  Otwórz plik",
            image=self.drop_icon,
            compound="left",
            style="Drop.TButton",
            command=self.open,
        )
        self.welcome.bind("<Configure>", self.draw_welcome)

        self.body = tk.Frame(root, bg=CANVAS)
        sidebar = tk.Frame(self.body, bg=SURFACE, width=158)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        side_header = tk.Frame(sidebar, bg=SURFACE, padx=14, pady=15)
        side_header.pack(fill="x")
        self.label(side_header, "Strony", 10, bold=True, bg=SURFACE).pack(side="left")
        self.page_count = tk.StringVar()
        self.label(side_header, self.page_count, 9, color=MUTED, bg=SURFACE).pack(
            side="right"
        )
        self.thumbnails = tk.Canvas(
            sidebar, bg=SURFACE, width=146, highlightthickness=0
        )
        self.thumbnails.pack(fill="both", expand=True)
        thumb_scroll = ttk.Scrollbar(
            sidebar,
            style="Slim.Vertical.TScrollbar",
            orient="vertical",
            command=self.thumbnails.yview,
        )
        self.thumbnails.configure(
            yscrollcommand=lambda first, last: self.thumbnail_scroll(
                thumb_scroll, first, last
            )
        )
        self.thumbnails.bind("<Configure>", lambda _: self.draw_thumbnails())
        self.thumbnails.bind("<Button-1>", self.choose_thumbnail)
        self.bind_scroll(self.thumbnails)
        tk.Frame(self.body, width=1, bg=BORDER).pack(side="left", fill="y")

        inspector = tk.Frame(self.body, bg=PAPER, width=310, padx=20, pady=20)
        inspector.pack(side="right", fill="y")
        inspector.pack_propagate(False)
        tk.Frame(self.body, width=1, bg=BORDER).pack(side="right", fill="y")
        self.label(inspector, "Edycja obiektu", 15, bold=True).pack(anchor="w")
        self.empty_inspector = tk.Frame(
            inspector,
            bg=SURFACE,
            padx=14,
            pady=14,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        self.label(
            self.empty_inspector, "Wybierz obiekt na stronie", 10, bold=True, bg=SURFACE
        ).pack(fill="x")
        self.label(
            self.empty_inspector,
            "Kliknij tekst, aby go edytować. Przeciągnij tekst, linię lub obraz, aby go przesunąć.",
            10,
            color=MUTED,
            bg=SURFACE,
            wrap=228,
        ).pack(fill="x", pady=(5, 0))
        self.graphic_fields = tk.Frame(inspector, bg=PAPER)
        self.graphic_label = tk.StringVar()
        self.graphic_feedback = tk.StringVar()
        self.label(self.graphic_fields, self.graphic_label, 11, bold=True).pack(
            fill="x"
        )
        self.label(
            self.graphic_fields,
            "Przeciągnij zaznaczony obiekt na stronie.",
            10,
            color=MUTED,
        ).pack(fill="x", pady=8)
        self.graphic_reset = self.button(
            self.graphic_fields,
            "Przywróć położenie",
            command=lambda: self.move_graphic((0, 0)),
        )
        self.graphic_reset.pack(fill="x")
        self.label(self.graphic_fields, self.graphic_feedback, 9, color=MUTED).pack(
            fill="x", pady=(8, 0)
        )

        self.fields = tk.Frame(inspector, bg=PAPER)
        self.label(self.fields, "Czcionka dokumentu", 9, bold=True).pack(anchor="w")
        self.details = tk.StringVar()
        self.label(self.fields, self.details, 10, color=MUTED).pack(
            fill="x", pady=(4, 17)
        )
        self.label(self.fields, "Nowa treść", 9, bold=True).pack(anchor="w")
        self.value = tk.StringVar()
        self.entry = ttk.Entry(
            self.fields,
            textvariable=self.value,
            style="Editor.TEntry",
            font=(UI_FONT, 11),
        )
        self.entry.pack(fill="x", pady=(7, 9), ipady=5)
        self.entry.bind("<Return>", lambda _: self.commit())
        self.apply_button = self.button(
            self.fields, "Zastosuj zmianę", style="Accent.TButton", command=self.commit
        )
        self.apply_button.pack(fill="x")
        self.reset_button = self.button(
            self.fields, "Przywróć oryginał", command=self.reset
        )
        self.feedback = tk.StringVar()
        self.label(self.fields, self.feedback, 9, color=MUTED).pack(
            fill="x", pady=(10, 0)
        )

        workspace = tk.Frame(self.body, bg=CANVAS)
        workspace.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(workspace, bg=SURFACE, padx=12, pady=7)
        bar.pack(fill="x")
        self.rule(workspace)
        self.previous = ttk.Button(
            bar, text="‹", width=2, command=lambda: self.navigate(-1)
        )
        self.previous.pack(side="left")
        self.page_label = tk.StringVar()
        self.label(bar, self.page_label, 9, bold=True, bg=SURFACE).pack(
            side="left", padx=8
        )
        self.next = ttk.Button(bar, text="›", width=2, command=lambda: self.navigate(1))
        self.next.pack(side="left")
        self.zoom_label = tk.StringVar()
        self.button(bar, "Dopasuj", command=self.fit_page).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(bar, text="+", width=2, command=lambda: self.zoom(0.15)).pack(
            side="right"
        )
        self.label(bar, self.zoom_label, 9, bold=True, bg=SURFACE).pack(
            side="right", padx=8
        )
        ttk.Button(bar, text="−", width=2, command=lambda: self.zoom(-0.15)).pack(
            side="right"
        )

        viewport = tk.Frame(workspace, bg=CANVAS)
        viewport.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(viewport, bg=CANVAS, highlightthickness=0)
        vertical = ttk.Scrollbar(
            viewport,
            style="Slim.Vertical.TScrollbar",
            orient="vertical",
            command=self.canvas.yview,
        )
        horizontal = ttk.Scrollbar(
            viewport,
            style="Slim.Horizontal.TScrollbar",
            orient="horizontal",
            command=self.canvas.xview,
        )
        self.canvas.configure(
            yscrollcommand=lambda first, last: self.set_scrollbar(
                vertical, first, last, vertical=True
            ),
            xscrollcommand=lambda first, last: self.set_scrollbar(
                horizontal, first, last, vertical=False
            ),
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.select)
        self.canvas.bind("<B1-Motion>", self.drag_fragment)
        self.canvas.bind("<ButtonRelease-1>", self.drop_fragment)
        self.canvas.bind("<Configure>", self.resize_page)
        self.bind_scroll(self.canvas)

        self.footer = tk.Frame(root, bg=PAPER)
        self.rule(self.footer)
        self.status = tk.StringVar()
        self.label(self.footer, self.status, 9, color=MUTED, wrap=680).pack(
            side="left", padx=16, pady=8
        )
        self.edit_count = tk.StringVar()
        self.label(self.footer, self.edit_count, 9, bold=True, color=ACCENT).pack(
            side="right", padx=16
        )
        modifier = "Command" if sys.platform == "darwin" else "Control"
        root.bind(f"<{modifier}-o>", lambda _: self.open())
        root.bind(f"<{modifier}-s>", lambda _: self.save())
        for surface in (root, self.welcome, self.canvas):
            surface.drop_target_register(DND_FILES)
            surface.dnd_bind("<<DropEnter>>", self.drop_hover)
            surface.dnd_bind("<<DropPosition>>", self.drop_hover)
            surface.dnd_bind("<<DropLeave>>", self.drop_leave)
            surface.dnd_bind("<<Drop>>", self.drop_file)

    @staticmethod
    def configure_styles():
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TButton",
            font=(UI_FONT, 10, "bold"),
            padding=(10, 6),
            borderwidth=1,
            background=PAPER,
            bordercolor=BORDER,
            foreground=INK,
            lightcolor=PAPER,
            darkcolor=PAPER,
            relief="flat",
            focusthickness=0,
        )
        style.map(
            "TButton",
            background=[
                ("disabled", SURFACE),
                ("pressed", "#e7e9f1"),
                ("active", TINT),
            ],
            foreground=[("disabled", "#8791a5")],
            bordercolor=[("focus", ACCENT)],
        )
        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground=PAPER,
            bordercolor=ACCENT,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
        )
        style.map(
            "Accent.TButton",
            background=[
                ("disabled", BORDER),
                ("pressed", "#2c1fab"),
                ("active", "#3929c1"),
            ],
            foreground=[("disabled", MUTED), ("!disabled", PAPER)],
            bordercolor=[("focus", "#271984"), ("active", ACCENT)],
        )
        style.configure(
            "Editor.TEntry",
            foreground=INK,
            padding=(9, 3),
            bordercolor=BORDER,
            lightcolor=PAPER,
            darkcolor=PAPER,
            fieldbackground=SURFACE,
        )
        style.map("Editor.TEntry", bordercolor=[("focus", ACCENT)])
        style.configure("Link.TButton", foreground=DROP_BLUE, padding=(0, 3))
        for orient in ("Vertical", "Horizontal"):
            name = f"Slim.{orient}.TScrollbar"
            style.layout(
                name,
                [
                    (
                        f"{orient}.Scrollbar.trough",
                        {
                            "sticky": "nswe",
                            "children": [
                                (f"{orient}.Scrollbar.thumb", {"sticky": "nswe"})
                            ],
                        },
                    )
                ],
            )
            style.configure(
                name,
                background="#bcc5d7",
                troughcolor=SURFACE,
                borderwidth=0,
                arrowsize=8,
                width=8,
                lightcolor="#bcc5d7",
                darkcolor="#bcc5d7",
            )

    def configure_drop_button(self):
        def image(size, shapes):
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">{shapes}</svg>'
            with pdf.open(stream=svg.encode(), filetype="svg") as document:
                pixmap = document[0].get_pixmap(alpha=True)
            return tk.PhotoImage(data=pixmap.tobytes("png"), format="PNG")

        self.drop_button_images = [
            image(22, f'<rect width="22" height="22" rx="10" fill="{color}"/>')
            for color in (DROP_BLUE, "#2346C8", "#1938AA")
        ]
        self.drop_icon = image(
            24,
            '<path d="M2,18 V6 Q2,4 4,4 H9 L12,7 H19 Q21,7 21,9 V11 '
            'M2,18 L5,11 H23 L20,19 Q20,20 18,20 H4 Q2,20 2,18Z" '
            'fill="none" stroke="white" stroke-width="1.7" stroke-linejoin="round"/>',
        )
        normal, hover, pressed = self.drop_button_images
        style = ttk.Style()
        style.element_create(
            "Drop.background",
            "image",
            normal,
            ("pressed", pressed),
            ("active", hover),
            border=10,
            sticky="nsew",
        )
        style.layout(
            "Drop.TButton",
            [
                (
                    "Drop.background",
                    {
                        "sticky": "nsew",
                        "children": [
                            (
                                "Button.focus",
                                {
                                    "sticky": "nsew",
                                    "children": [
                                        (
                                            "Button.padding",
                                            {
                                                "sticky": "nsew",
                                                "children": [
                                                    ("Button.label", {"sticky": "nsew"})
                                                ],
                                            },
                                        )
                                    ],
                                },
                            )
                        ],
                    },
                )
            ],
        )
        style.configure(
            "Drop.TButton",
            font=(UI_FONT, 12, "bold"),
            padding=(24, 11),
            foreground=PAPER,
        )

    def label(self, parent, text, size, bold=False, color=INK, bg=PAPER, wrap=265):
        options = (
            {"textvariable": text} if isinstance(text, tk.Variable) else {"text": text}
        )
        widget = tk.Label(
            parent,
            **options,
            font=(UI_FONT, size, "bold" if bold else "normal"),
            bg=bg,
            fg=color,
            justify="left",
            anchor="w",
            wraplength=wrap,
        )

        if isinstance(text, str):
            self.localize(widget, text)
        return widget

    def button(self, parent, text, **options):
        return self.localize(ttk.Button(parent, **options), text)

    def localize(self, widget, text):
        widget.configure(text=self.tr(text))
        self.localized.append((widget, text))
        return widget

    def tr(self, text, **values):
        return translate(self.language.get(), text, **values)

    def error_text(self, error):
        return (
            error.translated(self.language.get())
            if isinstance(error, EditorError)
            else str(error)
        )

    def set_status(self, text, **values):
        self.status_message = (text, values)
        self.status.set(self.tr(text, **values))

    def change_language(self, _event=None):
        self.localized = [
            (widget, text) for widget, text in self.localized if widget.winfo_exists()
        ]
        for widget, text in self.localized:
            widget.configure(text=self.tr(text))
        for tag, text in (
            ("drop-headline", "Przeciągnij plik tutaj"),
            ("drop-hint", "lub wybierz go z dysku"),
        ):
            self.welcome.itemconfigure(tag, text=self.tr(text))
        self.set_status(self.status_message[0], **self.status_message[1])
        if self.editor is not None:
            draft = self.value.get()
            self.update_document_labels()
            self.update_inspector()
            self.value.set(draft)

    @staticmethod
    def rule(parent):
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

    @staticmethod
    def document_mark(canvas, x, y, compact=False):
        radius, box, line = (16, ACCENT, PAPER) if compact else (31, TINT, ACCENT)
        canvas.create_oval(
            x - radius, y - radius, x + radius, y + radius, fill=box, outline=""
        )
        unit = 0.62 if compact else 1.15
        points = [
            (x + dx * unit, y + dy * unit)
            for dx, dy in [
                (-10, -14),
                (3, -14),
                (10, -7),
                (10, 14),
                (-10, 14),
                (-10, -14),
            ]
        ]
        canvas.create_line(points, fill=line, width=2, joinstyle="round")
        canvas.create_line(
            x + 3 * unit,
            y - 14 * unit,
            x + 3 * unit,
            y - 7 * unit,
            x + 10 * unit,
            y - 7 * unit,
            fill=line,
            width=2,
        )
        for offset in (0, 6):
            canvas.create_line(
                x - 5 * unit,
                y + offset * unit,
                x + 5 * unit,
                y + offset * unit,
                fill=line,
                width=2,
            )

    def draw_welcome(self, event):
        canvas = self.welcome
        canvas.delete("all")
        if event.width < 110 or event.height < 110:
            return
        points = []
        radius = 21
        left, top, right, bottom = 32, 28, event.width - 32, event.height - 28
        for cx, cy, angle in (
            (right - radius, top + radius, -90),
            (right - radius, bottom - radius, 0),
            (left + radius, bottom - radius, 90),
            (left + radius, top + radius, 180),
        ):
            for step in range(0, 91, 10):
                turn = radians(angle + step)
                points.extend((cx + radius * cos(turn), cy + radius * sin(turn)))
        canvas.create_polygon(
            points,
            outline=DROP_BORDER,
            fill=PAPER,
            width=2,
            dash=(8, 8),
            tags="drop-zone",
        )
        self.paint_drop_zone()
        x, y = event.width / 2, event.height / 2
        canvas.create_image(x, y - 68, image=self.drop_artwork)
        canvas.create_text(
            x,
            y + 43,
            text=self.tr("Przeciągnij plik tutaj"),
            tags="drop-headline",
            font=(UI_FONT, 24, "bold"),
            fill="#192543",
        )
        canvas.create_text(
            x,
            y + 78,
            text=self.tr("lub wybierz go z dysku"),
            tags="drop-hint",
            font=(UI_FONT, 12),
            fill="#566787",
        )
        canvas.create_window(x, y + 132, window=self.open_button)

    def paint_drop_zone(self):
        self.welcome.itemconfigure(
            "drop-zone",
            outline=DROP_BLUE if self.drop_active else DROP_BORDER,
            fill=DROP_ACTIVE if self.drop_active else PAPER,
        )

    def drop_hover(self, _event):
        if not self.drop_active:
            self.drop_active = True
            self.paint_drop_zone()
        return "copy"

    def drop_leave(self, _event=None):
        self.drop_active = False
        self.paint_drop_zone()

    def bind_scroll(self, canvas):
        def scroll(event):
            if getattr(event, "num", None) in (4, 5):
                steps = 3 if event.num == 4 else -3
            else:
                steps = (
                    event.delta
                    if sys.platform == "darwin"
                    else int(event.delta / 120) * 3
                )
            canvas.yview_scroll(-steps, "units")

        canvas.bind("<MouseWheel>", scroll)
        if sys.platform.startswith("linux"):
            canvas.bind("<Button-4>", scroll)
            canvas.bind("<Button-5>", scroll)

    def thumbnail_scroll(self, scrollbar, first, last):
        self.set_scrollbar(scrollbar, first, last, vertical=True)
        self.thumbnails.after_idle(self.draw_thumbnails)

    @staticmethod
    def set_scrollbar(scrollbar, first, last, vertical):
        scrollbar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            scrollbar.place_forget()
        elif vertical:
            scrollbar.place(
                relx=1, x=-2, y=2, relheight=1, height=-4, width=8, anchor="ne"
            )
            scrollbar.lift()
        else:
            scrollbar.place(
                x=2, rely=1, y=-2, relwidth=1, width=-4, height=8, anchor="sw"
            )
            scrollbar.lift()

    def draw_thumbnails(self):
        canvas = self.thumbnails
        if not self.editor or not canvas.winfo_ismapped():
            return
        count = len(self.editor.document)
        top = max(0, int(canvas.canvasy(0)) // 128)
        bottom = min(count, top + canvas.winfo_height() // 128 + 2)
        canvas.delete("all")
        self.previews = {
            number: image
            for number, image in self.previews.items()
            if top <= number < bottom
        }
        for number in range(top, bottom):
            y = number * 128
            active = number == self.number
            if active:
                canvas.create_rectangle(
                    8, y + 3, 135, y + 123, fill=TINT, outline="#cbc3fa"
                )
            if number not in self.previews:
                page = self.editor.document[number]
                scale = min(90 / page.rect.height, 92 / page.rect.width)
                try:
                    pixmap = self.editor.preview(number, scale)
                    self.previews[number] = tk.PhotoImage(
                        data=pixmap.tobytes("ppm"), format="PPM"
                    )
                except (ValueError, RuntimeError):
                    continue
            image = self.previews[number]
            x = 72 - image.width() / 2
            edge = y + 9 + (90 - image.height()) / 2
            canvas.create_rectangle(
                x - 1,
                edge - 1,
                x + image.width() + 1,
                edge + image.height() + 1,
                outline=BORDER,
            )
            canvas.create_image(x, edge, image=image, anchor="nw")
            canvas.create_text(
                72,
                y + 111,
                text=str(number + 1),
                fill=ACCENT if active else MUTED,
                font=(UI_FONT, 9, "bold" if active else "normal"),
            )

    def choose_thumbnail(self, event):
        self.navigate(int(self.thumbnails.canvasy(event.y)) // 128 - self.number)

    def fit_page(self):
        if self.editor:
            self.fit = True
            self.redraw()

    def resize_page(self, _event):
        if self.fit and self.editor:
            if self.resize_job is not None:
                self.root.after_cancel(self.resize_job)
            self.resize_job = self.root.after(70, self.finish_resize)
        else:
            self.position()

    def finish_resize(self):
        self.resize_job = None
        if self.fit:
            self.redraw()

    def can_discard(self):
        return not self.dirty or messagebox.askyesno(
            self.tr("Niezapisane zmiany"),
            self.tr("Odrzucić niezapisane zmiany?"),
            parent=self.root,
        )

    def close(self):
        if self.can_discard():
            self.root.destroy()

    def about(self):
        dialog = tk.Toplevel(self.root, background=PAPER)
        dialog.title(self.tr("O programie"))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        hero = tk.Canvas(
            dialog, width=506, height=148, bg="#EEF3FF", highlightthickness=0
        )
        hero.pack()
        hero.create_image(370, 74, image=self.about_artwork)
        hero.create_text(
            28, 57, text="PDF Editor", anchor="w", fill=INK, font=(UI_FONT, 24, "bold")
        )
        hero.create_rectangle(28, 83, 91, 109, fill=PAPER, outline="")
        hero.create_text(
            38,
            96,
            text=APP_VERSION,
            anchor="w",
            fill=DROP_BLUE,
            font=(UI_FONT, 10, "bold"),
        )

        body = tk.Frame(dialog, bg=PAPER, padx=28, pady=21)
        body.pack(fill="x")
        author = self.about_detail(body, "Autor", "author")
        self.label(author, "cloudWebium • Rafał Będkowski", 11, bold=True).pack(
            anchor="w"
        )
        website = "https://www.cloudwebium.com/"
        ttk.Button(
            author,
            text=website,
            style="Link.TButton",
            command=lambda: self.open_website(dialog, website),
        ).pack(anchor="w")
        license_row = self.about_detail(body, "Licencja", "license")
        self.label(license_row, "GNU AGPLv3", 11).pack(anchor="w")
        self.rule(dialog)
        footer = tk.Frame(dialog, bg=PAPER, padx=24, pady=12)
        footer.pack(fill="x")
        self.button(footer, "Zamknij", command=dialog.destroy).pack(side="right")
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.update_idletasks()
        x = (
            self.root.winfo_rootx()
            + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        )
        y = (
            self.root.winfo_rooty()
            + (self.root.winfo_height() - dialog.winfo_reqheight()) // 2
        )
        dialog.geometry(f"+{x}+{y}")
        dialog.grab_set()
        dialog.focus_set()

    def about_detail(self, parent, heading, icon):
        row = tk.Frame(parent, bg=PAPER)
        row.pack(fill="x", pady=(0, 12) if icon == "author" else 0)
        badge = tk.Canvas(row, width=38, height=38, bg="#F3F6FC", highlightthickness=0)
        badge.pack(side="left", anchor="n", padx=(0, 14))
        if icon == "author":
            badge.create_oval(15, 8, 23, 16, outline=DROP_BLUE, width=2)
            badge.create_arc(
                10,
                18,
                28,
                34,
                start=0,
                extent=180,
                style="arc",
                outline=DROP_BLUE,
                width=2,
            )
        else:
            badge.create_polygon(
                19,
                8,
                28,
                12,
                27,
                24,
                19,
                30,
                11,
                24,
                10,
                12,
                fill="",
                outline=DROP_BLUE,
                width=2,
            )
            badge.create_line(15, 18, 18, 21, 23, 15, fill=DROP_BLUE, width=2)
        details = tk.Frame(row, bg=PAPER)
        details.pack(side="left", fill="x", expand=True)
        self.label(details, heading, 9, color=MUTED).pack(anchor="w")
        return details

    def open_website(self, parent, url):
        if not webbrowser.open(url):
            messagebox.showerror(
                self.tr("O programie"),
                self.tr("Nie można otworzyć witryny."),
                parent=parent,
            )

    def drop_file(self, event):
        self.drop_leave()
        paths = self.root.tk.splitlist(event.data)
        if len(paths) != 1 or Path(paths[0]).suffix.lower() != ".pdf":
            messagebox.showinfo(
                self.tr("Otwórz PDF"),
                self.tr("Upuść jeden plik PDF."),
                parent=self.root,
            )
            return "refuse_drop"
        return "copy" if self.open(paths[0]) else "refuse_drop"

    def open(self, path=None):
        if path is None:
            path = filedialog.askopenfilename(
                filetypes=[(self.tr("Dokument PDF"), "*.pdf")]
            )
        if not path or not self.can_discard():
            return
        try:
            editor = Editor(path)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(
                self.tr("Nie można otworzyć PDF"),
                self.error_text(error),
                parent=self.root,
            )
            return
        if self.editor:
            self.editor.document.close()
        self.editor, self.path, self.number = editor, Path(path), 0
        self.selection = None
        self.graphic_selection = None
        self.dirty = False
        self.fit = True
        self.previews.clear()
        self.update_document_labels()
        self.welcome.pack_forget()
        self.header_open.pack(side="right")
        self.document_actions.pack(side="right", padx=(0, 8))
        self.filename_label.pack(side="left", padx=20)
        self.footer.pack(side="bottom", fill="x")
        self.body.pack(fill="both", expand=True)
        self.thumbnails.configure(scrollregion=(0, 0, 146, len(editor.document) * 128))
        self.thumbnails.yview_moveto(0)
        self.root.update_idletasks()
        self.show_page()
        return True

    def update_document_labels(self):
        self.filename.set(self.path.name + ("  •" if self.dirty else ""))
        count = len(self.editor.changed) + len(self.editor.graphic_offsets)
        self.edit_count.set(
            self.tr("Zmienione obiekty  {count}", count=count) if count else ""
        )

    def update_navigation(self):
        count = len(self.editor.document) if self.editor else 0
        self.previous.configure(state="normal" if self.number > 0 else "disabled")
        self.next.configure(state="normal" if self.number + 1 < count else "disabled")
        self.page_label.set(f"{self.number + 1} / {count}")
        self.page_count.set(str(count))

    def navigate(self, delta):
        if (
            delta
            and self.editor
            and 0 <= self.number + delta < len(self.editor.document)
        ):
            self.number += delta
            self.show_page()

    def show_page(self):
        self.update_navigation()
        self.selection = None
        self.graphic_selection = None
        self.drag_start = None
        self.update_inspector()
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        thumb_top = self.thumbnails.canvasy(0)
        row_top = self.number * 128
        if (
            row_top < thumb_top
            or row_top + 128 > thumb_top + self.thumbnails.winfo_height()
        ):
            self.thumbnails.yview_moveto(row_top / (len(self.editor.document) * 128))
        self.draw_thumbnails()
        try:
            self.redraw()
            scan = self.editor.needs_ocr(self.number)
            if scan and self.number not in self.editor.pages:
                self.set_status("Wykryto skan. Trwa OCR w języku polskim i angielskim…")
                self.root.update_idletasks()
            fragments = self.editor.fragments(self.number, TESSDATA)
            self.fragment_boxes = self.editor.display_bounds(self.number)
            if scan:
                self.set_status(
                    "Skan · zakończono OCR · czcionka i tło edytowanych pól są przybliżone"
                    if fragments
                    else "Skan · OCR nie rozpoznał tekstu na tej stronie"
                )
            else:
                self.set_status(
                    "Przeciągnij tekst, linię lub obraz, aby zmienić położenie."
                )
        except (OSError, ValueError, RuntimeError) as error:
            if isinstance(error, EditorError):
                self.set_status(error.message, **error.values)
            else:
                self.set_status(str(error))

    def zoom(self, delta):
        if self.editor:
            self.fit = False
            self.scale = round(max(0.20, min(3.0, self.scale + delta)), 2)
            self.redraw()

    def redraw(self):
        if self.fit:
            rect = self.editor.document[self.number].rect
            self.scale = max(
                0.10,
                min(
                    2.0,
                    (self.canvas.winfo_width() - 64) / rect.width,
                    (self.canvas.winfo_height() - 52) / rect.height,
                ),
            )
        pixmap = self.editor.preview(self.number, self.scale)
        self.fragment_boxes = self.editor.display_bounds(self.number)
        self.image = tk.PhotoImage(data=pixmap.tobytes("ppm"), format="PPM")
        self.zoom_label.set(f"{self.scale:.0%}")
        self.position()

    def position(self):
        self.canvas.delete("all")
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if self.image is None:
            return
        self.left = max(28, (width - self.image.width()) / 2)
        self.top = max(22, (height - self.image.height()) / 2)
        right, bottom = self.left + self.image.width(), self.top + self.image.height()
        self.canvas.create_rectangle(
            self.left + 3,
            self.top + 4,
            right + 4,
            bottom + 5,
            fill="#d9deea",
            outline="",
        )
        self.canvas.create_rectangle(
            self.left - 1,
            self.top - 1,
            right + 1,
            bottom + 1,
            fill=PAPER,
            outline=BORDER,
        )
        self.canvas.create_image(self.left, self.top, anchor="nw", image=self.image)
        self.canvas.configure(
            scrollregion=(0, 0, max(width, right + 28), max(height, bottom + 22))
        )
        self.draw_selection()

    def draw_selection(self):
        bounds = self.selected_bounds()
        if bounds is not None:
            self.outline(bounds, "selection")

    def selected_bounds(self):
        if self.graphic_selection is not None:
            return self.editor.graphic_bounds(self.number, self.graphic_selection)
        if self.selection is not None:
            return self.fragment_boxes.get(self.selection)
        return None

    def outline(self, bounds, tag, dash=None):
        page = self.editor.document[self.number]
        rect = bounds * page.rotation_matrix
        self.canvas.create_rectangle(
            self.left + rect.x0 * self.scale - 2,
            self.top + rect.y0 * self.scale - 2,
            self.left + rect.x1 * self.scale + 2,
            self.top + rect.y1 * self.scale + 2,
            outline=ACCENT,
            width=2,
            tags=tag,
            dash=dash,
        )

    def page_point(self, event):
        page = self.editor.document[self.number]
        return (
            pdf.Point(
                (self.canvas.canvasx(event.x) - self.left) / self.scale,
                (self.canvas.canvasy(event.y) - self.top) / self.scale,
            )
            * page.derotation_matrix
        )

    def select(self, event):
        self.drag_start = None
        if not self.editor or self.number not in self.editor.pages:
            return
        point = self.page_point(event)
        choices = [
            (rect.get_area(), "text", index)
            for index, rect in self.fragment_boxes.items()
            if point in rect + (-2, -2, 2, 2)
        ]
        try:
            graphics = self.editor.page_graphics(self.number)
        except (PdfReadError, OSError, ValueError, RuntimeError) as error:
            self.set_status(
                "Nie można odczytać grafiki na tej stronie. {error}", error=error
            )
            self.editor.graphics[self.number] = []
            graphics = []
        for index in range(len(graphics)):
            rect = self.editor.graphic_bounds(self.number, index)
            if point in rect + (-2, -2, 2, 2):
                choices.append((rect.get_area(), "graphic", index))
        _, kind, index = min(choices) if choices else (0, "", None)
        selected = index if kind == "text" else None
        graphic = index if kind == "graphic" else None
        if graphic is not None or (
            selected is not None and self.editor.pages[self.number][selected].editable
        ):
            self.drag_start = point
        if selected == self.selection and graphic == self.graphic_selection:
            return
        self.selection = selected
        self.graphic_selection = graphic
        self.position()
        self.update_inspector()
        if self.selection is not None and str(self.entry["state"]) == "normal":
            self.entry.focus_set()

    def drag_fragment(self, event):
        if self.drag_start is None:
            return
        delta = self.page_point(event) - self.drag_start
        self.canvas.delete("drag")
        if abs(delta) * self.scale >= 4:
            box = self.selected_bounds()
            self.outline(box + (delta.x, delta.y, delta.x, delta.y), "drag", (4, 3))

    def drop_fragment(self, event):
        if self.drag_start is None:
            return
        delta = self.page_point(event) - self.drag_start
        self.drag_start = None
        self.canvas.delete("drag")
        if abs(delta) * self.scale < 4:
            return
        if self.graphic_selection is not None:
            key = self.number, self.graphic_selection
            dx, dy = self.editor.graphic_offsets.get(key, (0, 0))
            self.move_graphic((dx + delta.x, dy + delta.y))
            return
        key = self.number, self.selection
        dx, dy = self.editor.offsets.get(key, (0, 0))
        value = self.editor.value(*key)
        draft = self.value.get()
        self.change(value, (dx + delta.x, dy + delta.y))
        if draft != value:
            self.value.set(draft)

    def update_inspector(self):
        self.feedback.set("")
        self.graphic_feedback.set("")
        if self.graphic_selection is not None:
            self.fields.pack_forget()
            self.empty_inspector.pack_forget()
            self.graphic_fields.pack(fill="x", pady=(18, 0))
            graphic = self.editor.page_graphics(self.number)[self.graphic_selection]
            self.graphic_label.set(self.tr(graphic.label))
            moved = (self.number, self.graphic_selection) in self.editor.graphic_offsets
            self.graphic_reset.configure(state="normal" if moved else "disabled")
            return
        self.graphic_fields.pack_forget()
        if self.selection is None:
            self.value.set("")
            self.fields.pack_forget()
            self.empty_inspector.pack(fill="x", pady=(17, 0))
            return
        self.empty_inspector.pack_forget()
        self.fields.pack(fill="x", pady=(20, 0))
        fragment = self.editor.pages[self.number][self.selection]
        key = self.number, self.selection
        scan = self.number in self.editor.scans
        self.details.set(
            self.tr("OCR · przybliżony krój i rozmiar")
            if scan
            else self.tr(
                "{family} · {size:.1f} pkt", family=fragment.family, size=fragment.size
            )
        )
        value = self.editor.edits.get(key, fragment.text)
        self.value.set(value)
        self.entry.configure(state="normal" if fragment.editable else "disabled")
        self.apply_button.configure(state=self.entry["state"])
        if key in self.editor.changed:
            self.reset_button.pack(
                fill="x", pady=(7, 0), before=self.fields.winfo_children()[-1]
            )
        else:
            self.reset_button.pack_forget()
        if not fragment.editable:
            self.feedback.set(self.tr("Ten fragment ma nietypowy kierunek pisma."))
        elif value.strip():
            try:
                face = self.editor.fonts.match(
                    self.editor.document[self.number], fragment, value, scan
                )
                self.feedback.set(f"{self.tr(face.label)} · {face.font.name}")
            except (ValueError, RuntimeError) as error:
                self.feedback.set(self.error_text(error))

    def move_graphic(self, offset):
        key = self.number, self.graphic_selection
        offsets = self.editor.graphic_offsets
        previous = offsets.get(key)
        if offset == (0, 0):
            offsets.pop(key, None)
        else:
            offsets[key] = offset
        try:
            page = self.editor.document[self.number]
            page_box = page.rect * page.derotation_matrix
            if (self.editor.graphic_bounds(*key) & page_box).is_empty:
                raise EditorError(
                    "Obiekt musi pozostać przynajmniej częściowo na stronie."
                )
            self.redraw()
        except (PdfReadError, OSError, ValueError, RuntimeError) as error:
            if previous is None:
                offsets.pop(key, None)
            else:
                offsets[key] = previous
            self.graphic_feedback.set(self.error_text(error))
            return
        self.dirty |= offsets.get(key) != previous
        self.refresh_changed_page()

    def commit(self):
        if self.selection is not None:
            self.change(self.value.get())

    def reset(self):
        if self.selection is not None:
            self.change(self.editor.pages[self.number][self.selection].text, (0, 0))

    def change(self, value, offset=None):
        key = self.number, self.selection
        before = self.editor.edits.get(key)
        old_offset = self.editor.offsets.get(key)
        original = self.editor.pages[self.number][self.selection].text
        if value == original:
            self.editor.edits.pop(key, None)
        else:
            self.editor.edits[key] = value
        if offset is not None:
            if offset == (0, 0):
                self.editor.offsets.pop(key, None)
            else:
                self.editor.offsets[key] = offset
        try:
            self.redraw()
        except (OSError, ValueError, RuntimeError) as error:
            if before is None:
                self.editor.edits.pop(key, None)
            else:
                self.editor.edits[key] = before
            if old_offset is None:
                self.editor.offsets.pop(key, None)
            else:
                self.editor.offsets[key] = old_offset
            self.feedback.set(self.error_text(error))
            return
        self.dirty |= (
            self.editor.edits.get(key) != before
            or self.editor.offsets.get(key) != old_offset
        )
        self.refresh_changed_page()

    def refresh_changed_page(self):
        self.update_document_labels()
        self.previews.pop(self.number, None)
        self.draw_thumbnails()
        self.update_inspector()

    def save(self):
        if not self.editor:
            return
        filename = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialdir=self.path.parent,
            initialfile=f"{self.path.stem}-{self.tr('edycja')}.pdf",
        )
        if not filename:
            return
        destination = Path(filename)
        temporary = None
        try:
            if destination.resolve() == self.path.resolve() or (
                destination.exists()
                and self.path.exists()
                and destination.samefile(self.path)
            ):
                messagebox.showerror(
                    self.tr("Zapis kopii"),
                    self.tr("Wybierz inną nazwę niż nazwa pliku źródłowego."),
                    parent=self.root,
                )
                return
            with tempfile.NamedTemporaryFile(
                dir=destination.parent, suffix=".pdf", delete=False
            ) as handle:
                temporary = Path(handle.name)
            self.editor.export(temporary)
            os.replace(temporary, destination)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror(
                self.tr("Zapis kopii"), self.error_text(error), parent=self.root
            )
            return
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        self.dirty = False
        self.update_document_labels()
        self.set_status("Zapisano kopię · {name}", name=destination.name)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        with (
            tempfile.TemporaryDirectory() as work,
            pdf.open() as document,
            pdf.open() as raster,
        ):
            page = document.new_page()
            page.insert_font(
                fontname="PackagedFont", fontfile=FONT_ASSETS / "Inter-SemiBold.ttf"
            )
            page.insert_text(
                (60, 80), "Original document", fontsize=24, fontname="PackagedFont"
            )
            page.draw_line((60, 100), (160, 100))
            image = raster.new_page(width=400, height=180)
            image.insert_text((45, 80), "FAKTURA TESTOWA", fontsize=28)
            scan = document.new_page(width=400, height=180)
            scan.insert_image(
                scan.rect, pixmap=image.get_pixmap(matrix=pdf.Matrix(2, 2))
            )
            source = Path(work) / "input.pdf"
            target = Path(work) / "output.pdf"
            document.subset_fonts()
            document.save(source)
            editor = Editor(source)
            try:
                editor.fragments(0, TESSDATA)
                editor.edits[0, 0] = "Łódź"
                editor.page_graphics(0)
                editor.graphic_offsets[0, 0] = (10, 5)
                editor.export(target)
                with pdf.open(target) as result:
                    span = result[0].get_text("dict")["blocks"][0]["lines"][0]["spans"][
                        0
                    ]
                    if (
                        span["text"] != "Łódź"
                        or span["font"] != "Inter-SemiBold"
                        or span["size"] != 24
                    ):
                        raise RuntimeError(
                            "Test podmiany tekstu w PDF nie powiódł się."
                        )
                    line = result[0].get_drawings()[0]["rect"]
                    if not (abs(line.x0 - 70) < 0.01 and abs(line.y0 - 105) < 0.01):
                        raise RuntimeError(
                            "Test przesuwania grafiki w PDF nie powiódł się."
                        )
                fragments = editor.fragments(1, TESSDATA)
                if not any("FAKTURA" in fragment.text for fragment in fragments):
                    raise RuntimeError("Test OCR nie powiódł się.")
            finally:
                editor.document.close()
        Path(sys.argv[2]).write_text("OK\n", encoding="utf-8")
    else:
        root = TkinterDnD.Tk()
        app = Application(root)
        if len(sys.argv) == 2:
            root.after_idle(app.open, sys.argv[1])
        root.mainloop()
