from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
import os
import time
from typing import Dict, List, Optional, Tuple

from farming_game import FarmGame


class FarmingGameApp(tk.Tk):
    GRID_COLORS = {
        None: "#8b5a2b",
        "Rice": "#6aa84f",
        "Wheat": "#d6b04c",
        "Pulses": "#67a84f",
        "Sugarcane": "#5d8c3f",
        "Maize": "#e3c14d",
        "Cotton": "#b78ac6",
        "Barley": "#c8a44e",
        "Soybean": "#73b55b",
        "Groundnut": "#8f6a3d",
        "Vegetables": "#59a95a",
    }

    def __init__(self) -> None:
        super().__init__()
        self.title("Smart Farming Game")
        self.geometry("1280x860")
        self.minsize(1180, 780)
        self.configure(bg="#5d8f3d")

        self.game = FarmGame(seed=7)
        self.running = False
        self.selected_crop: Optional[str] = None
        self.selected_cell: Optional[Tuple[int, int]] = None
        self.cell_timers: Dict[Tuple[int, int], Dict[str, int]] = {}
        self.timer_job: Optional[str] = None

        self.soil_var = tk.StringVar(value="70/100")
        self.water_var = tk.StringVar(value="70/100")
        self.money_var = tk.StringVar(value="100")
        self.season_var = tk.StringVar(value="Spring")
        self.ai_var = tk.StringVar(value="Recommended Crop: -")
        self.event_var = tk.StringVar(value="Event: Ready")
        self.status_var = tk.StringVar(value="Status: Not started")
        self.selected_crop_var = tk.StringVar(value="Selected Crop: None")
        self.selected_cell_var = tk.StringVar(value="Selected Cell: None")
        self.timer_vars = {
            "water": tk.StringVar(value="60s"),
            "fertilizer": tk.StringVar(value="60s"),
            "harvest": tk.StringVar(value="45s"),
        }

        self.crop_buttons: Dict[str, tk.Button] = {}
        self.cell_buttons: Dict[Tuple[int, int], tk.Button] = {}
        self.cell_canvases: Dict[Tuple[int, int], tk.Canvas] = {}
        self._dynamic_image_cache: Dict[Tuple[str, int], tk.PhotoImage] = {}
        self.season_job: Optional[str] = None
        # store two sizes per crop: 'thumb' for selection buttons, 'tile' for grid
        self.crop_images: Dict[str, Dict[str, Optional[tk.PhotoImage]]] = {}
        self.IMAGE_MAP = {
            "Rice": "assets/rice.png",
            "Wheat": "assets/wheat-plant.png",
            "Pulses": "assets/red-beans.png",
            "Sugarcane": "assets/sugar-cane.png",
            "Maize": "assets/corn.png",
            "Cotton": "assets/cotton.png",
            "Barley": "assets/barley.png",
            "Soybean": "assets/healthy.png",
            "Groundnut": "assets/peanuts.png",
            "Vegetables": "assets/vegetable.png",
        }

        def _load_and_resize(path: str, size: Tuple[int, int]) -> Optional[tk.PhotoImage]:
            # Try Pillow for high-quality resizing, fall back to PhotoImage.subsample
            try:
                from PIL import Image, ImageTk  # type: ignore
            except Exception:
                Image = None

            fullpath = os.path.join(os.path.dirname(__file__), os.path.normpath(path))
            if Image is not None:
                try:
                    im = Image.open(fullpath).convert("RGBA")
                    im = im.resize(size, Image.LANCZOS)
                    return ImageTk.PhotoImage(im)
                except Exception:
                    return None
            else:
                try:
                    base = tk.PhotoImage(file=fullpath)
                    w, h = base.width(), base.height()
                    fx = max(1, int(round(w / size[0])))
                    fy = max(1, int(round(h / size[1])))
                    factor = max(fx, fy)
                    if factor > 1:
                        return base.subsample(factor, factor)
                    return base
                except Exception:
                    return None

        # target sizes
        thumb_size = (56, 56)
        tile_size = (96, 96)
        for name, relpath in self.IMAGE_MAP.items():
            thumb = _load_and_resize(relpath, thumb_size)
            tile = _load_and_resize(relpath, tile_size)
            self.crop_images[name] = {"thumb": thumb, "tile": tile}

        self._build_minimax_console()
        self._build_ui()
        self._refresh_all()

    def _build_minimax_console(self) -> None:
        self.tree_console = tk.Toplevel(self)
        self.tree_console.title("Live Alpha-Beta Minimax Tree")
        self.tree_console.geometry("500x600")
        
        # Withdraw window if user tries to close it rather than destroying it
        self.tree_console.protocol("WM_DELETE_WINDOW", self.tree_console.withdraw)
        
        scroll = tk.Scrollbar(self.tree_console)
        scroll.pack(side="right", fill="y")
        
        self.tree_text = tk.Text(self.tree_console, bg="black", fg="lime", font=("Consolas", 10), yscrollcommand=scroll.set)
        self.tree_text.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.tree_text.yview)

    def _refresh_minimax_console(self) -> None:
        if getattr(self, "tree_console", None) and self.tree_console.winfo_exists() and self.tree_console.state() == "normal":
            try:
                tree_str = self.game.render_minimax_tree(depth=2, branch_limit=4)
                scroll_pos = self.tree_text.yview()
                self.tree_text.configure(state="normal")
                self.tree_text.delete("1.0", "end")
                self.tree_text.insert("1.0", f"Live Minimax Evaluation:\n------------------------\n{tree_str}")
                self.tree_text.configure(state="disabled")
                self.tree_text.yview_moveto(scroll_pos[0])
            except Exception:
                pass

    def _build_ui(self) -> None:
        # a single main canvas to hold the global background image
        self.app_bg_canvas = tk.Canvas(self, highlightthickness=0)
        self.app_bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)

        # attempt to load the global backdrop image
        self._original_bg_img = None
        self._app_bg_photo = None
        backdrop_path = os.path.join(os.path.dirname(__file__), "assets", "backdrop.jpg")
        if not os.path.exists(backdrop_path):
            backdrop_path = os.path.join(os.path.dirname(__file__), "assets", "backdrop.png")
        if os.path.exists(backdrop_path):
            try:
                from PIL import Image
                self._original_bg_img = Image.open(backdrop_path).convert("RGBA")
            except Exception:
                pass

        self.app_bg_canvas.bind("<Configure>", self._on_app_resize)

        # frames are placed directly onto the app_bg_canvas
        self.top_frame = tk.Frame(self.app_bg_canvas, bg="#2a4f67", height=86, padx=12, pady=12)
        self.top_frame.place(relx=0, rely=0, relwidth=1, anchor="nw")
        self.top_frame.pack_propagate(False)

        stats = tk.Frame(self.top_frame, bg="#2a4f67")
        stats.pack(fill="x")
        self._stat_card(stats, "SOIL", self.soil_var, 0)
        self._stat_card(stats, "WATER", self.water_var, 1)
        self._stat_card(stats, "MONEY", self.money_var, 2)
        self._stat_card(stats, "SEASON", self.season_var, 3)

        self.bottom_frame = tk.Frame(self.app_bg_canvas, bg="#f2d7a1", height=190, padx=12, pady=12, bd=4, relief="ridge")
        self.bottom_frame.place(relx=0, rely=1.0, relwidth=1, anchor="sw")
        self.bottom_frame.pack_propagate(False)
        self._build_bottom_panel(self.bottom_frame)

        self.left_frame = tk.Frame(self.app_bg_canvas, bg="#6f4a20", width=250, padx=12, pady=12, bd=4, relief="ridge")
        # will position left and right frames dynamically in _on_app_resize so they fill available height
        self.left_frame.pack_propagate(False)
        self._build_left_panel(self.left_frame)

        self.right_frame = tk.Frame(self.app_bg_canvas, bg="#6f4a20", width=300, padx=12, pady=12, bd=4, relief="ridge")
        self.right_frame.pack_propagate(False)
        self._build_right_panel(self.right_frame)

        # build the center grid without a background frame so the backdrop flows through
        self._build_center_panel()

    def _stat_card(self, parent: tk.Frame, title: str, variable: tk.StringVar, column: int) -> None:
        card = tk.Frame(parent, bg="#123b52", padx=10, pady=8, bd=2, relief="groove")
        card.grid(row=0, column=column, padx=8, sticky="nsew")
        parent.grid_columnconfigure(column, weight=1)
        tk.Label(card, text=title, fg="white", bg="#123b52", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(card, textvariable=variable, fg="#ffd77a", bg="#123b52", font=("Segoe UI", 16, "bold")).pack(anchor="w")

    def _build_left_panel(self, parent: tk.Frame) -> None:
        tk.Label(parent, text="ACTIONS", bg="#6f4a20", fg="#fff5cc", font=("Segoe UI", 18, "bold")).pack(fill="x", pady=(0, 10))

        control_strip = tk.Frame(parent, bg="#6f4a20")
        control_strip.pack(fill="x", pady=(0, 10))
        tk.Button(
            control_strip,
            text="Start Game",
            command=self.start_game,
            bg="#ffd24d",
            fg="#5b3b00",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Button(
            control_strip,
            text="Reset Game",
            command=self.reset_game,
            bg="#d96b1f",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
        ).pack(side="left", fill="x", expand=True)

        control_strip_2 = tk.Frame(parent, bg="#6f4a20")
        control_strip_2.pack(fill="x", pady=(0, 10))
        tk.Button(
            control_strip_2,
            text="Advance Season",
            command=self.next_season,
            bg="#9c6328",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
        ).pack(fill="x", expand=True)

        tk.Label(parent, textvariable=self.selected_crop_var, bg="#6f4a20", fg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(parent, textvariable=self.selected_cell_var, bg="#6f4a20", fg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))

        bottom_tools_frame = tk.Frame(parent, bg="#6f4a20")
        bottom_tools_frame.pack(side="bottom", fill="x", pady=(12, 0))

        tk.Button(
            bottom_tools_frame,
            text="Show Minimax Tree",
            command=self.tree_console.deiconify,
            bg="#3c6b44",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
        ).pack(fill="x", expand=True, pady=(0, 10))

        tk.Label(bottom_tools_frame, text="TOOLS", bg="#6f4a20", fg="#fff5cc", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 6))
        tool_frame = tk.Frame(bottom_tools_frame, bg="#6f4a20")
        tool_frame.pack(fill="x", pady=(0, 0))
        btn_water = tk.Button(
            tool_frame,
            text="Water",
            command=lambda: self.apply_action("water"),
            bg="#2f97db",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
            padx=10,
            pady=8,
        )
        btn_fert = tk.Button(
            tool_frame,
            text="Fertilize",
            command=lambda: self.apply_action("fertilizer"),
            bg="#8640c8",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
            padx=10,
            pady=8,
        )
        btn_harv = tk.Button(
            tool_frame,
            text="Harvest",
            command=lambda: self.apply_action("harvest"),
            bg="#ef7e17",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            bd=3,
            relief="raised",
            padx=10,
            pady=8,
        )
        btn_water.grid(row=0, column=0, sticky="ew", padx=6)
        btn_fert.grid(row=0, column=1, sticky="ew", padx=6)
        btn_harv.grid(row=0, column=2, sticky="ew", padx=6)
        tool_frame.grid_columnconfigure(0, weight=1)
        tool_frame.grid_columnconfigure(1, weight=1)
        tool_frame.grid_columnconfigure(2, weight=1)

        # make crop selection scrollable
        crop_box = tk.Frame(parent, bg="#6f4a20")
        crop_box.pack(fill="both", expand=True)
        crop_canvas = tk.Canvas(crop_box, bg="#6f4a20", highlightthickness=0, height=300)
        crop_scroll = tk.Scrollbar(crop_box, orient="vertical", command=crop_canvas.yview)
        crop_canvas.configure(yscrollcommand=crop_scroll.set)
        crop_canvas.pack(side="left", fill="both", expand=True)
        crop_scroll.pack(side="right", fill="y")
        crop_frame = tk.Frame(crop_canvas, bg="#6f4a20")
        crop_canvas.create_window((0, 0), window=crop_frame, anchor="nw")

        def _on_frame_config(event):
            crop_canvas.configure(scrollregion=crop_canvas.bbox("all"))

        crop_frame.bind("<Configure>", _on_frame_config)

        # allow mousewheel scrolling when cursor is over the crop list
        def _on_mousewheel(event):
            if event.delta:
                crop_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                # Linux event
                crop_canvas.yview_scroll(1 if event.num == 5 else -1, "units")

        crop_canvas.bind_all("<MouseWheel>", _on_mousewheel)
        crop_canvas.bind_all("<Button-4>", _on_mousewheel)
        crop_canvas.bind_all("<Button-5>", _on_mousewheel)

        crop_names = [
            "Rice", "Wheat", "Pulses", "Sugarcane", "Maize",
            "Cotton", "Barley", "Soybean", "Groundnut", "Vegetables",
        ]
        for index, crop_name in enumerate(crop_names):
            img_entry = self.crop_images.get(crop_name, {})
            thumb = img_entry.get("thumb") if img_entry else None
            
            crop_cost = self.game.crops[crop_name].cost if crop_name in self.game.crops else 0

            button = tk.Button(
                crop_frame,
                text=f"{crop_name} (${crop_cost})",
                image=thumb if thumb is not None else None,
                compound="top",
                command=lambda name=crop_name: self.select_crop(name),
                bg="#48a63d",
                fg="white",
                activebackground="#3a8b30",
                activeforeground="white",
                font=("Segoe UI", 9, "bold"),
                bd=2,
                relief="raised",
            )
            # arrange 3 per row and center via column weights
            button.grid(row=index // 3, column=index % 3, sticky="ew", padx=6, pady=6)
            self.crop_buttons[crop_name] = button

        crop_frame.grid_columnconfigure(0, weight=1)
        crop_frame.grid_columnconfigure(1, weight=1)
        crop_frame.grid_columnconfigure(2, weight=1)

    def _tool_button(self, parent: tk.Frame, text: str, color: str, command) -> None:
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=color,
            fg="white",
            activebackground=color,
            activeforeground="white",
            font=("Segoe UI", 11, "bold"),
            bd=2,
            relief="raised",
        )
        button.pack(fill="x", pady=4)

    def _build_center_panel(self) -> None:
        # header box for AI var floats on the backdrop
        self.center_header = tk.Frame(self.app_bg_canvas, bg="#7db34b", bd=2, relief="ridge", padx=10, pady=5)
        tk.Label(self.center_header, text="MY FARM", bg="#7db34b", fg="#fff6cc", font=("Segoe UI", 20, "bold")).pack()
        tk.Label(self.center_header, textvariable=self.ai_var, bg="#7db34b", fg="#143814", font=("Segoe UI", 11, "bold")).pack()
        self.app_bg_canvas.create_window(0, 0, window=self.center_header, anchor="n", tags=("center_header",))

        # create cell canvases and place as windows directly on the global bg canvas
        for row in range(FarmGame.GRID_SIZE):
            for col in range(FarmGame.GRID_SIZE):
                c = tk.Canvas(self.app_bg_canvas, bg=self.GRID_COLORS[None], highlightthickness=2, bd=0)
                c.bind("<Button-1>", lambda ev, r=row, c=col: self.select_cell(r, c))
                self.cell_canvases[(row, col)] = c
                # placeholders; will be positioned in _on_app_resize
                self.app_bg_canvas.create_window(0, 0, window=c, anchor="nw", tags=(f"cell_{row}_{col}",))

    def _build_right_panel(self, parent: tk.Frame) -> None:
        tk.Label(parent, text="AI ASSISTANT", bg="#6f4a20", fg="#fff5cc", font=("Segoe UI", 18, "bold")).pack(fill="x")

        # AI assistant text area with scrollbar
        ai_text_frame = tk.Frame(parent, bg="#6f4a20")
        ai_text_frame.pack(fill="both", expand=True, pady=(8, 8))

        ai_scroll = tk.Scrollbar(ai_text_frame)
        ai_scroll.pack(side="right", fill="y")

        self.ai_text = tk.Text(ai_text_frame, height=18, width=34, wrap="word", bg="#eef7ea", fg="#133311", font=("Consolas", 10), yscrollcommand=ai_scroll.set)
        self.ai_text.pack(side="left", fill="both", expand=True)
        ai_scroll.config(command=self.ai_text.yview)

        self.ai_text.configure(state="disabled")

        tk.Button(
            parent,
            text="ANALYZE",
            command=self._update_ai_panel,
            bg="#48a63d",
            fg="white",
            font=("Segoe UI", 12, "bold"),
            bd=3,
            relief="raised",
        ).pack(fill="x", pady=(4, 10))

        # show a compact timer/status summary under assistant
        timer_box = tk.Frame(parent, bg="#5b411d", bd=2, relief="sunken", padx=8, pady=8)
        timer_box.pack(fill="x")
        tk.Label(timer_box, text="TIMER SYSTEM", bg="#5b411d", fg="#fff5cc", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self._timer_row(timer_box, "Watering", self.timer_vars["water"], "#2f97db")
        self._timer_row(timer_box, "Fertilizer", self.timer_vars["fertilizer"], "#8640c8")
        self._timer_row(timer_box, "Harvest", self.timer_vars["harvest"], "#ef7e17")

        tk.Label(parent, textvariable=self.event_var, bg="#6f4a20", fg="#b8ff87", font=("Segoe UI", 10, "bold"), wraplength=270, justify="left").pack(anchor="w", pady=(10, 0))
        tk.Label(parent, textvariable=self.status_var, bg="#6f4a20", fg="white", font=("Segoe UI", 10, "bold"), wraplength=270, justify="left").pack(anchor="w", pady=(2, 0))

    def _timer_row(self, parent: tk.Frame, label: str, variable: tk.StringVar, color: str) -> None:
        row = tk.Frame(parent, bg="#5b411d")
        row.pack(fill="x", pady=2)
        tk.Label(row, text=label, bg="#5b411d", fg="white", font=("Segoe UI", 10, "bold"), width=10, anchor="w").pack(side="left")
        tk.Label(row, textvariable=variable, bg=color, fg="white", font=("Consolas", 11, "bold"), width=7).pack(side="left")

    def _build_bottom_panel(self, parent: tk.Frame) -> None:
        summary = tk.Frame(parent, bg="#f2d7a1")
        summary.pack(side="left", fill="y")
        tk.Label(summary, text="OUTPUT PANEL", bg="#f2d7a1", fg="#6f4a20", font=("Segoe UI", 14, "bold")).pack(anchor="w")

        self.log = tk.Text(parent, height=7, bg="#fffdf4", fg="#183018", font=("Consolas", 10), wrap="word")
        self.log.pack(side="left", fill="both", expand=True, padx=(12, 0))

    # season wheel removed; replaced by AI assistant panel on the right

    def _append_log(self, message: str) -> None:
        self.log.insert("end", message + "\n")
        self.log.see("end")

    def _refresh_stats(self) -> None:
        self.soil_var.set(f"{self.game.state.soil}/100")
        self.water_var.set(f"{self.game.state.water}/100")
        self.money_var.set(str(self.game.state.money))
        self.season_var.set(self.game.current_season())
        recommendation, _ = self.game.recommend_crop(depth=3)
        self.ai_var.set(f"Recommended Crop: {recommendation}")
        self.status_var.set(f"Status: {self.game.game_result().capitalize()}")
        # season is displayed at the top; AI panel updated separately

    def _refresh_grid(self) -> None:
        # render each cell canvas; cell size is driven by canvas dimensions handled in _on_grid_resize
        for row in range(FarmGame.GRID_SIZE):
            for col in range(FarmGame.GRID_SIZE):
                crop_name = self.game.state.grid[row][col]
                c = self.cell_canvases[(row, col)]
                # clear canvas
                c.delete("all")
                # background rectangle
                w = int(c.cget("width")) if c.cget("width") else c.winfo_width()
                h = int(c.cget("height")) if c.cget("height") else c.winfo_height()
                size = min(max(w, 40), max(h, 40))
                bg_color = self.GRID_COLORS.get(crop_name, self.GRID_COLORS[None])
                c.create_rectangle(0, 0, w, h, fill=bg_color, outline="#332512", width=3)

                # change visual box appearance if planted
                if crop_name:
                    c.create_rectangle(3, 3, w-3, h-3, fill=bg_color, outline="#8bd15c", width=2)

                # image sizing: crops fit inside the box nicely without overlapping
                img_size = int(size * 0.70)
                img = None
                if crop_name:
                    img = self._get_dynamic_image(crop_name, img_size)
                else:
                    # show placeholder thumb if available
                    img = None

                if img:
                    # center image
                    cx = w // 2
                    cy = h // 2 - 10
                    c.create_image(cx, cy, image=img)
                    # keep a reference to prevent GC
                    c._img = img

                # timers text
                timers = self.cell_timers.get((row, col))
                if timers:
                    wtxt = timers.get("water") if isinstance(timers.get("water"), int) else "--"
                    ftxt = timers.get("fertilizer") if isinstance(timers.get("fertilizer"), int) else ("Done" if timers.get("fertilized") else "--")
                    
                    hval = timers.get("harvest")
                    if isinstance(hval, int):
                        htxt = str(hval)
                    elif timers.get("harvest_started"):
                        htxt = "Started"
                    elif timers.get("watered") and timers.get("fertilized"):
                        planted = timers.get("planted_at", time.time())
                        rem = max(0, int(60 - (time.time() - planted)))
                        htxt = f"Wait:{rem}s"
                    else:
                        htxt = "Awaiting"
                        
                    txt = f"W:{wtxt} F:{ftxt} H:{htxt}"
                    c.create_text(w//2, h-14, text=txt, font=("Consolas", 9, "bold"), fill="#ffffff")

                # selection highlight
                if self.selected_cell == (row, col):
                    c.configure(highlightthickness=4, highlightbackground="#ffd24d")
                else:
                    c.configure(highlightthickness=2, highlightbackground="#4b3a20")

    def _refresh_timer_labels(self) -> None:
        if self.selected_cell and self.selected_cell in self.cell_timers:
            timers = self.cell_timers[self.selected_cell]
            self.timer_vars["water"].set(f"{timers.get('water', '--')}s" if not timers.get("watered") else "Done")
            self.timer_vars["fertilizer"].set(f"{timers.get('fertilizer', '--')}s" if not timers.get("fertilized") else "Done")
            
            hval = timers.get("harvest")
            if isinstance(hval, int):
                self.timer_vars["harvest"].set(f"{hval}s")
            elif timers.get("watered") and timers.get("fertilized"):
                planted = timers.get("planted_at", time.time())
                rem = max(0, int(60 - (time.time() - planted)))
                self.timer_vars["harvest"].set(f"Wait {rem}s")
            else:
                self.timer_vars["harvest"].set("Pending")
        else:
            self.timer_vars["water"].set("--")
            self.timer_vars["fertilizer"].set("--")
            self.timer_vars["harvest"].set("--")

    def _refresh_all(self) -> None:
        self._refresh_stats()
        self._refresh_grid()
        self._refresh_timer_labels()
        self.selected_crop_var.set(f"Selected Crop: {self.selected_crop or 'None'}")
        if self.selected_cell is None:
            self.selected_cell_var.set("Selected Cell: None")
        else:
            self.selected_cell_var.set(f"Selected Cell: {self.selected_cell[0] + 1}, {self.selected_cell[1] + 1}")
        # refresh AI assistant panel with up-to-date recommendations
        try:
            self._update_ai_panel()
        except Exception:
            # don't break UI refresh on AI update errors
            pass
        
        # update the minimax console tree visually
        try:
            self._refresh_minimax_console()
        except Exception:
            pass

    def _get_dynamic_image(self, crop_name: str, size: int) -> Optional[tk.PhotoImage]:
        key = (crop_name, size)
        if key in self._dynamic_image_cache:
            return self._dynamic_image_cache[key]

        relpath = self.IMAGE_MAP.get(crop_name)
        if not relpath:
            return None
        fullpath = os.path.join(os.path.dirname(__file__), os.path.normpath(relpath))
        try:
            from PIL import Image, ImageTk  # type: ignore

            im = Image.open(fullpath).convert("RGBA")
            im = im.resize((size, size), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im)
            self._dynamic_image_cache[key] = photo
            return photo
        except Exception:
            # fallback to previously loaded tile if size close
            existing = self.crop_images.get(crop_name, {}).get("tile")
            return existing

    def _on_app_resize(self, event) -> None:
        w, h = event.width, event.height
        if w <= 1 or h <= 1:
            return

        # 1. Update background image
        if self._original_bg_img is not None:
            try:
                from PIL import Image, ImageTk  # type: ignore
                im = self._original_bg_img.resize((w, h), Image.LANCZOS)
                self._app_bg_photo = ImageTk.PhotoImage(im)
                self.app_bg_canvas.delete("bg")
                self.app_bg_canvas.create_image(0, 0, anchor="nw", image=self._app_bg_photo, tags=("bg",))
                self.app_bg_canvas.tag_lower("bg")
            except Exception:
                pass

        # 2. Position dynamic frames: left, right and center grids
        self.top_frame.update_idletasks()
        self.bottom_frame.update_idletasks()
        
        top_h = self.top_frame.winfo_height() if self.top_frame.winfo_height() > 10 else 86
        bottom_h = self.bottom_frame.winfo_height() if self.bottom_frame.winfo_height() > 10 else 190

        # side panels placement
        mid_h = h - top_h - bottom_h
        self.left_frame.place(x=10, y=top_h + 10, width=250, height=mid_h - 20)
        self.right_frame.place(x=w - 310, y=top_h + 10, width=300, height=mid_h - 20)
        
        # grid space
        left_w = 270  # left frame (250) + pad
        right_w = 320 # right frame (300) + pad
        cw = w - left_w - right_w
        ch = mid_h

        if cw < 50 or ch < 50:
            return

        # Header position
        hx = left_w + cw // 2
        hy = top_h + 10
        self.app_bg_canvas.coords("center_header", hx, hy)
        
        self.center_header.update_idletasks()
        head_h = self.center_header.winfo_height() if self.center_header.winfo_height() > 10 else 70

        grid_y_start = hy + head_h + 10
        grid_area_h = h - bottom_h - grid_y_start - 20
        if grid_area_h < 50:
            grid_area_h = 50

        # Calculate cell size
        pad = 6
        available_size = min(cw, grid_area_h) * 0.95
        cell_size = int((available_size - (FarmGame.GRID_SIZE - 1) * pad) / FarmGame.GRID_SIZE)
        cell_size = max(40, cell_size)

        total_size = FarmGame.GRID_SIZE * cell_size + (FarmGame.GRID_SIZE - 1) * pad
        start_x = left_w + (cw - total_size) // 2
        start_y = grid_y_start + (grid_area_h - total_size) // 2

        for row in range(FarmGame.GRID_SIZE):
            for col in range(FarmGame.GRID_SIZE):
                tag = f"cell_{row}_{col}"
                x = start_x + col * (cell_size + pad)
                y = start_y + row * (cell_size + pad)
                self.app_bg_canvas.coords(tag, x, y)
                c = self.cell_canvases.get((row, col))
                if c:
                    try:
                        c.config(width=cell_size, height=cell_size)
                    except Exception:
                        pass
        
        # Finally refresh grid rendering
        try:
            self._refresh_grid()
        except:
            pass

    def select_crop(self, crop_name: str) -> None:
        if not self.running:
            messagebox.showinfo("Start Game", "Click Start Game first.")
            return

        self.selected_crop = crop_name
        self.game.record_crop_selection(crop_name, True)
        self._append_log(f"Crop selected: {crop_name}")
        self._refresh_all()

        if self.selected_cell and self.game.state.grid[self.selected_cell[0]][self.selected_cell[1]] is None:
            self._plant_selected_crop()

    def select_cell(self, row: int, col: int) -> None:
        if not self.running:
            messagebox.showinfo("Start Game", "Click Start Game first.")
            return

        self.selected_cell = (row, col)
        self._append_log(f"Cell selected: ({row + 1}, {col + 1})")
        self._refresh_all()

        if self.selected_crop and self.game.state.grid[row][col] is None:
            self._plant_selected_crop()

    def _plant_selected_crop(self) -> None:
        if not self.selected_cell or not self.selected_crop:
            return

        row, col = self.selected_cell
        if self.game.state.grid[row][col] is not None:
            return

        result = self.game.plant_crop(row, col, self.selected_crop, logger=self._append_log)
        
        if result.get("disaster"):
            died_pos = result.get("died_pos")
            if died_pos in self.cell_timers:
                del self.cell_timers[died_pos]
            
            if not result.get("new_crop_survived"):
                self.game.record_crop_selection(self.selected_crop, False)
                self.selected_crop = None
                self._check_end_state()
                self._refresh_all()
                return
            
        # timers: remaining seconds for water/fertilizer; harvest is None until ready
        self.cell_timers[(row, col)] = {
            "water": 60,
            "fertilizer": 60,
            "harvest": None,
            "watered": False,
            "fertilized": False,
            "harvest_started": False,
            "planted_at": time.time(),
        }
        self.game.record_crop_selection(self.selected_crop, False)
        self.selected_crop = None
        self._append_log(str(result["crop"]) + " planted successfully.")
        self._check_end_state()
        self._refresh_all()

    def apply_action(self, action_name: str) -> None:
        if not self.running:
            messagebox.showinfo("Start Game", "Click Start Game first.")
            return

        if not self.selected_cell:
            self.event_var.set("Event: Select a crop cell first")
            return

        row, col = self.selected_cell
        if self.game.state.grid[row][col] is None:
            self.event_var.set("Event: No crop planted in the selected cell")
            return

        timers = self.cell_timers.setdefault((row, col), {"water": 60, "fertilizer": 60, "harvest": None, "watered": False, "fertilized": False, "harvest_started": False, "planted_at": time.time()})

        if action_name == "fertilizer" and not timers.get("watered", False):
            self.event_var.set("Event: Must pour water before applying fertilizer")
            self._append_log("Cannot fertilize: water must be poured first.")
            return

        # Early-harvest: if harvest hasn't started (not watered+fertilized + 60s), harvesting yields no money
        if action_name == "harvest" and not timers.get("harvest_started", False):
            # remove crop without awarding payout
            crop_name = self.game.state.grid[row][col]
            self.game.state.grid[row][col] = None
            self.cell_timers.pop((row, col), None)
            self._append_log(f"Harvested {crop_name} too early at ({row},{col}) — no payment awarded.")
            self.event_var.set("Event: Harvested too early — no payment")
            self._check_end_state()
            self._refresh_all()
            return

        # compute elapsed for timed actions; skip for harvest if harvest timer is None
        if action_name in {"water", "fertilizer"}:
            elapsed = {"water": 60, "fertilizer": 60}[action_name] - (timers.get(action_name) or 0)
        else:
            # harvest elapsed: if we have a harvest timer, compute elapsed against configured limit
            elapsed = 45 - (timers.get("harvest") or 0)

        result = self.game.perform_crop_action(row, col, action_name, int(elapsed), logger=self._append_log)

        if action_name in {"water", "fertilizer"} and result["success"]:
            timers[action_name] = 0
            # mark flags
            if action_name == "water":
                timers["watered"] = True
            if action_name == "fertilizer":
                timers["fertilized"] = True
            self.event_var.set(f"Event: {result['message']}")
            # if both treatments done and 60s passed since planting, start harvest timer
            planted = timers.get("planted_at", time.time())
            if timers.get("watered") and timers.get("fertilized"):
                if time.time() - planted >= 60:
                    if not timers.get("harvest_started"):
                        timers["harvest"] = 45
                        timers["harvest_started"] = True
                        self._append_log(f"Harvest timer started for cell ({row},{col})")
                else:
                    self._append_log(f"Treatments done; harvest will start after maturation for cell ({row},{col})")
        elif action_name == "harvest":
            if result["success"]:
                # normal harvest: clear timers
                self.cell_timers.pop((row, col), None)
                self.event_var.set(f"Event: {result['message']}")
            else:
                self.event_var.set(f"Event: {result['message']}")

        self._check_end_state()
        self._refresh_all()

    def next_season(self) -> None:
        if not self.running:
            messagebox.showinfo("Start Game", "Click Start Game first.")
            return

        result = self.game.advance_season(logger=self._append_log)
        self.event_var.set(f"Event: {result['event']}")
        # update AI assistant instead of a visual season wheel
        try:
            self._update_ai_panel()
        except Exception:
            pass
        self._check_end_state()
        self._refresh_all()

    def _update_ai_panel(self) -> None:
        if not hasattr(self, "ai_text"):
            return

        season = self.game.current_season()
        try:
            recommendation, _ = self.game.recommend_crop(depth=3)
        except Exception:
            recommendation = None
        lines: List[str] = []
        lines.append(f"Season: {season}")
        lines.append("")
        lines.append("Recommendation:")
        if recommendation:
            lines.append(f"- Best crop (profit): {recommendation}")
        else:
            lines.append("- No recommendation available")
        lines.append("")
        lines.append("Planted crops and advice:")
        any_planted = False
        for row in range(FarmGame.GRID_SIZE):
            for col in range(FarmGame.GRID_SIZE):
                crop = self.game.state.grid[row][col]
                if not crop:
                    continue
                any_planted = True
                lines.append(f"- Cell {row+1},{col+1}: {crop}")
                # crop details
                try:
                    crop_obj = self.game.crops.get(crop)
                    if crop_obj:
                        lines.append(f"  Cost: {crop_obj.cost}  Profit: {crop_obj.profit}  Water usage: {crop_obj.water_usage}  Soil impact: {crop_obj.soil_impact}")
                except Exception:
                    pass

                # incompatible crops advice
                try:
                    incompatible = set()
                    for pair in getattr(self.game, "incompatible_pairs", set()):
                        if crop in pair:
                            incompatible.update(pair)
                    incompatible.discard(crop)
                    
                    # compatible crops advice
                    all_crops = set(self.game.crops.keys())
                    compatible = all_crops - incompatible - {crop}
                    
                    if incompatible:
                        lines.append(f"  Avoid planting beside: {', '.join(sorted(incompatible))}")
                    if compatible:
                        lines.append(f"  Good to plant beside: {', '.join(sorted(compatible))}")
                except Exception:
                    pass

                # neighbor check for incompatible crops
                neigh_warned = False
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = row + dr, col + dc
                    if 0 <= nr < FarmGame.GRID_SIZE and 0 <= nc < FarmGame.GRID_SIZE:
                        neigh = self.game.state.grid[nr][nc]
                        if neigh and neigh in incompatible:
                            if not neigh_warned:
                                lines.append(f"  Warning: adjacent incompatible crop present ({nr+1},{nc+1}): {neigh}")
                                neigh_warned = True

                timers = self.cell_timers.get((row, col), {}) or {}
                # Fertilize advice when fertilizer timer hits half
                try:
                    fert_val = timers.get("fertilizer")
                    if isinstance(fert_val, int):
                        if fert_val <= (self.game.ACTION_FERTILIZER_LIMIT // 2):
                            lines.append(f"  Fertilize soon (fertilizer timer: {fert_val}s)")
                        else:
                            lines.append(f"  Fertilizer in {fert_val}s")
                    else:
                        # if fertilizer already applied
                        if timers.get("fertilized"):
                            lines.append(f"  Fertilized")
                except Exception:
                    pass

                # Harvest advice
                try:
                    hval = timers.get("harvest")
                    if isinstance(hval, int):
                        if hval <= 10:
                            lines.append(f"  Harvest NOW ({hval}s)")
                        elif hval <= (self.game.ACTION_HARVEST_LIMIT // 2):
                            lines.append(f"  Harvest soon ({hval}s left)")
                        else:
                            lines.append(f"  Harvest in {hval}s")
                    else:
                        # harvest not started yet
                        if timers.get("watered") and timers.get("fertilized"):
                            planted = timers.get("planted_at", time.time())
                            remaining = max(0, int(60 - (time.time() - planted)))
                            lines.append(f"  Maturing — harvest will start in {remaining}s")
                        else:
                            lines.append(f"  Awaiting water/fertilizer before harvest timer starts")
                except Exception:
                    pass

        if not any_planted:
            lines.append("- No crops planted currently.")

        lines.append("")
        lines.append("How to achieve maximum profit:")
        lines.append("- Plant recommended crops in empty cells.")
        lines.append("- Keep watering and fertilizing; fertilize when fertilizer timer <= half to maximize yield.")
        lines.append("- Harvest when harvest timer is low (<=10s) or when mature.")
        lines.append("")
        lines.append(f"Money: {self.game.state.money}")

        text = "\n".join(lines)
        try:
            scroll_pos = self.ai_text.yview()
            self.ai_text.configure(state="normal")
            self.ai_text.delete("1.0", "end")
            self.ai_text.insert("1.0", text)
            self.ai_text.configure(state="disabled")
            self.ai_text.yview_moveto(scroll_pos[0])
        except Exception:
            # ignore UI write errors
            pass

    def start_game(self) -> None:
        self.game.reset()
        self.running = True
        self.selected_crop = None
        self.selected_cell = None
        self.cell_timers.clear()
        self.log.delete("1.0", "end")
        self._append_log("Game started.")
        self._append_log(self.game.render_minimax_tree(depth=2, branch_limit=2))
        self.event_var.set("Event: Game ready")
        self._schedule_tick()
        # start automatic season advancement every 60s
        if self.season_job is not None:
            try:
                self.after_cancel(self.season_job)
            except Exception:
                pass
        self.season_job = self.after(60000, self._auto_advance_season)
        self._refresh_all()

    def reset_game(self) -> None:
        self.game.reset()
        self.running = False
        self.selected_crop = None
        self.selected_cell = None
        self.cell_timers.clear()
        self.log.delete("1.0", "end")
        self._append_log("Game reset.")
        self.event_var.set("Event: Game reset")
        self.status_var.set("Status: Not started")
        self._refresh_all()
        # cancel auto season advancement
        if self.season_job is not None:
            try:
                self.after_cancel(self.season_job)
            except Exception:
                pass
            self.season_job = None

    def _schedule_tick(self) -> None:
        if self.timer_job is not None:
            self.after_cancel(self.timer_job)
        self.timer_job = self.after(1000, self._tick)

    def _tick(self) -> None:
        if not self.running:
            return

        expired: List[Tuple[int, int, str]] = []
        for cell, timers in list(self.cell_timers.items()):
            row, col = cell
            if self.game.state.grid[row][col] is None:
                self.cell_timers.pop(cell, None)
                continue

            # if treatments completed and harvest not started, start harvest timer after 60s from planting
            try:
                if (
                    not timers.get("harvest_started", False)
                    and timers.get("watered")
                    and timers.get("fertilized")
                    and timers.get("harvest") is None
                ):
                    planted = timers.get("planted_at", 0)
                    if time.time() - planted >= 60:
                        timers["harvest"] = 45
                        timers["harvest_started"] = True
                        self._append_log(f"Harvest timer auto-started for cell ({row},{col})")
            except Exception:
                pass

            for action_name in ["water", "fertilizer", "harvest"]:
                val = timers.get(action_name)
                if isinstance(val, int) and val > 0:
                    timers[action_name] -= 1
                    if timers[action_name] == 0:
                        expired.append((row, col, action_name))

        for row, col, action_name in expired:
            if self.game.state.grid[row][col] is not None:
                self.game.crop_dies(row, col, action_name, 0, logger=self._append_log)
                self.cell_timers.pop((row, col), None)
                if self.selected_cell == (row, col):
                    self.event_var.set(f"Event: Crop died after missing {action_name}")

        self._refresh_all()
        self._check_end_state()
        self._schedule_tick()

    def _auto_advance_season(self) -> None:
        # automatically advance season every 60s while running
        if self.running:
            try:
                self.next_season()
            except Exception:
                pass
        # reschedule
        try:
            self.season_job = self.after(60000, self._auto_advance_season)
        except Exception:
            self.season_job = None

    def _check_end_state(self) -> None:
        result = self.game.game_result()
        if result == "ongoing":
            return

        self.running = False
        self.status_var.set(f"Status: {result.capitalize()}")
        self.event_var.set(f"Event: Game {result}")
        self._append_log(f"Game finished: {result}")
        
        final_money = self.game.state.money
        
        # clear board when game ends
        try:
            self.game.reset()
        except Exception:
            pass
        self.cell_timers.clear()
        # clear canvases
        for c in self.cell_canvases.values():
            try:
                c.delete("all")
            except Exception:
                pass
        self._refresh_all()
        messagebox.showinfo("Game Over", f"You {result}! Final money: {final_money}")


def launch_app() -> None:
    app = FarmingGameApp()
    app.mainloop()


if __name__ == "__main__":
    launch_app()