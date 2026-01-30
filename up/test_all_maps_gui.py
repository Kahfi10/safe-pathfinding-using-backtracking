import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

from backtracking_pathfinding import BacktrackingPathfinder


BASE_DIR = os.path.dirname(__file__)
FIGURE_DIR = os.path.join(BASE_DIR, "figure")
os.makedirs(FIGURE_DIR, exist_ok=True)

MAPS = [
    ("8room_000", os.path.join(BASE_DIR, "..", "10map", "8room_000.map")),
    ("8room_001", os.path.join(BASE_DIR, "..", "10map", "8room_001.map")),
    ("8room_002", os.path.join(BASE_DIR, "..", "10map", "8room_002.map")),
    ("16room_000", os.path.join(BASE_DIR, "..", "10map", "16room_000.map")),
    ("16room_001", os.path.join(BASE_DIR, "..", "10map", "16room_001.map")),
    ("16room_002", os.path.join(BASE_DIR, "..", "10map", "16room_002.map")),
    ("32room_000", os.path.join(BASE_DIR, "..", "10map", "32room_000.map")),
    ("32room_001", os.path.join(BASE_DIR, "..", "10map", "32room_001.map")),
    ("32room_002", os.path.join(BASE_DIR, "..", "10map", "32room_002.map")),
]


def test_map_gui(map_name: str, map_path: str, log_fn, preview_fn):
    log_fn(f"\n{'=' * 70}")
    log_fn(f"TESTING: {map_name}")
    log_fn(f"Path: {map_path}")
    log_fn('=' * 70)

    if not os.path.exists(map_path):
        log_fn(f"ERROR: Map file tidak ditemukan: {map_path}")
        return {"map": map_name, "status": "MISSING"}

    try:
        pathfinder = BacktrackingPathfinder(map_path, safety_priority=0.8)
        log_fn(f"Denah berhasil dimuat: {pathfinder.rows} x {pathfinder.cols} grid")

        # Set danger zones dengan lebih detail
        fire_zones = [
            (pathfinder.rows // 2, pathfinder.cols // 2),
            (pathfinder.rows // 2 + 1, pathfinder.cols // 2),
            (pathfinder.rows // 2, pathfinder.cols // 2 + 1),
        ]
        smoke_zones = [
            (pathfinder.rows // 2 - 1, pathfinder.cols // 2),
            (pathfinder.rows // 2, pathfinder.cols // 2 - 1),
            (pathfinder.rows // 2 + 1, pathfinder.cols // 2),
        ]
        pathfinder.set_danger_zones(fire_zones, smoke_zones)
        log_fn(f"Zona bahaya ditetapkan:")
        log_fn(f"   - Api: {len(fire_zones)} area")
        log_fn(f"   - Asap: {len(smoke_zones)} area")

        # Set exit points
        exits = [
            (10, 10),
            (10, pathfinder.cols - 10),
            (pathfinder.rows - 10, 10),
            (pathfinder.rows - 10, pathfinder.cols - 10),
        ]
        pathfinder.set_exit_points(exits)

        # Tentukan start dan end dengan jelas
        start_pos = (20, 20)
        end_pos = (pathfinder.rows - 20, pathfinder.cols - 20)
        pathfinder.set_start_end(start_pos, end_pos)
        
        log_fn(f"\nMencari jalur evakuasi...")
        log_fn(f"   START (Posisi awal): {start_pos}")
        log_fn(f"   FINISH (Tujuan): {end_pos}")

        start_time = time.time()
        success, elapsed_time, path_length, safety_score = pathfinder.find_path(timeout=120)
        elapsed_time = elapsed_time if elapsed_time else (time.time() - start_time) * 1000

        if success:
            log_fn(f"\nSUCCESS: JALUR EVAKUASI DITEMUKAN!")
            log_fn(f"{'─' * 70}")
            log_fn(f"HASIL ANALISIS:")
            log_fn(f"   Waktu komputasi: {elapsed_time:.2f} ms")
            log_fn(f"   Panjang jalur: {path_length} langkah")
            log_fn(f"   Safety score: {safety_score:.2f}/100")
            
            if safety_score >= 80:
                status = "AMAN"
            elif safety_score >= 50:
                status = "CUKUP AMAN"
            else:
                status = "BERBAHAYA"
            log_fn(f"   Status: {status}")
            
            log_fn(f"\nMembuat visualisasi...")
            viz_name = map_name.replace('.map', '') + "_result.png"
            output_path = os.path.join(FIGURE_DIR, viz_name)
            pathfinder.visualize_path(output_path, show_visited=True)
            log_fn(f"Visualisasi disimpan: {viz_name}")
            preview_fn(output_path)

            return {
                "map": map_name,
                "status": "SUCCESS",
                "time_ms": elapsed_time,
                "path_length": path_length,
                "safety_score": safety_score,
                "grid_size": f"{pathfinder.rows}x{pathfinder.cols}",
                "image": output_path,
            }
        else:
            log_fn(f"\nFAILED: Path tidak ditemukan (timeout atau tidak ada solusi)")
            log_fn(f"   Grid size: {pathfinder.rows}x{pathfinder.cols}")
            return {"map": map_name, "status": "FAILED", "grid_size": f"{pathfinder.rows}x{pathfinder.cols}"}

    except Exception as exc:  # Avoid crashing UI thread
        log_fn(f"\nERROR: {type(exc).__name__}: {exc}")
        import traceback
        log_fn(traceback.format_exc())
        return {"map": map_name, "status": "ERROR", "error": str(exc)}


class TestAllMapsGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Test All Maps - GUI")
        self.root.geometry("1200x760")
        self.root.minsize(1024, 700)

        self.preview_image = None
        self.original_image = None
        self.progress_var = tk.DoubleVar(value=0)
        self.current_map_var = tk.StringVar(value="Belum berjalan")
        
        # Zoom and pan variables
        self.zoom_level = 1.0
        self.pan_start_x = 0
        self.pan_start_y = 0
        self.canvas_offset_x = 0
        self.canvas_offset_y = 0
        
        self._setup_style()
        self._build_layout()

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        accent = "#0ea5e9"  # bright cyan accent
        bg = "#f8fafc"
        card = "#ffffff"
        fg = "#1e293b"
        fg_light = "#64748b"

        self.root.configure(bg=bg)
        style.configure("TFrame", background=bg)
        style.configure("Card.TFrame", background=card, relief="solid", borderwidth=1)
        style.configure("TLabel", background=bg, foreground=fg, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=bg, foreground=fg, font=("Segoe UI Semibold", 18))
        style.configure("SubHeader.TLabel", background=bg, foreground=fg_light, font=("Segoe UI", 9))
        style.configure("TitleCard.TLabel", background=card, foreground=fg, font=("Segoe UI Semibold", 11))
        style.configure("Accent.TButton", font=("Segoe UI Semibold", 10), padding=8)
        style.map("Accent.TButton", background=[("!disabled", accent), ("active", "#0284c7")], foreground=[("!disabled", "#ffffff"), ("active", "#ffffff")])
        style.configure("TButton", font=("Segoe UI", 9), padding=6)
        style.configure("Card.TLabelframe", background=card, foreground=fg, font=("Segoe UI Semibold", 10), borderwidth=1, relief="solid")
        style.configure("Card.TLabelframe.Label", background=card, foreground=fg)
        style.configure("Strip.TSeparator", background="#e2e8f0")
        style.configure("TProgressbar", troughcolor="#e2e8f0", background=accent, bordercolor="#cbd5e1", lightcolor=accent, darkcolor=accent, thickness=8)

    def _build_layout(self):
        header = ttk.Frame(self.root, padding=(14, 10))
        header.pack(fill=tk.X)
        ttk.Label(header, text="🚨 Evacuation Path Tester", style="Header.TLabel").pack(anchor=tk.W)
        ttk.Label(header, text="Uji batch semua peta, lihat log real-time dan preview jalur aman", style="SubHeader.TLabel").pack(anchor=tk.W)

        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(main, style="Card.TFrame", padding=12)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        ttk.Label(left, text="Pilih map", style="TitleCard.TLabel").pack(anchor=tk.W, pady=(0, 6))
        self.listbox = tk.Listbox(left, selectmode=tk.MULTIPLE, height=12, exportselection=False, bg="#f1f5f9", fg="#1e293b", highlightthickness=1, highlightbackground="#cbd5e1", selectbackground="#0ea5e9", selectforeground="#ffffff", relief=tk.FLAT, font=("Segoe UI", 9))
        for name, _ in MAPS:
            self.listbox.insert(tk.END, name)
        self.listbox.pack(fill=tk.X, pady=4)

        quick_frame = ttk.Frame(left, style="Card.TFrame")
        quick_frame.pack(fill=tk.X, pady=(2, 6))
        ttk.Button(quick_frame, text="Select all", style="Accent.TButton", command=lambda: self.listbox.select_set(0, tk.END)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        ttk.Button(quick_frame, text="Clear", command=lambda: self.listbox.selection_clear(0, tk.END)).pack(side=tk.LEFT, expand=True, fill=tk.X)

        btn_frame = ttk.Frame(left, style="Card.TFrame")
        btn_frame.pack(fill=tk.X, pady=6)
        self.run_selected_btn = ttk.Button(btn_frame, text="Run selected", style="Accent.TButton", command=self._run_selected)
        self.run_selected_btn.pack(fill=tk.X, pady=2)
        self.run_all_btn = ttk.Button(btn_frame, text="Run all", command=self._run_all)
        self.run_all_btn.pack(fill=tk.X, pady=2)

        ttk.Separator(left, style="Strip.TSeparator").pack(fill=tk.X, pady=8)

        ttk.Label(left, text="Status", style="TitleCard.TLabel").pack(anchor=tk.W)
        self.status_var = tk.StringVar(value="Idle")
        status_label = tk.Label(left, textvariable=self.status_var, fg="#0ea5e9", bg="#f1f5f9", font=("Segoe UI Semibold", 9), padx=8, pady=6, relief=tk.FLAT, anchor=tk.W)
        status_label.pack(fill=tk.X, pady=(4, 6))

        ttk.Label(left, textvariable=self.current_map_var, style="SubHeader.TLabel").pack(anchor=tk.W)
        ttk.Progressbar(left, variable=self.progress_var, maximum=100).pack(fill=tk.X, pady=(6, 0))

        right = ttk.Frame(main, style="Card.TFrame", padding=12)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        log_frame = ttk.Labelframe(right, text="Log", style="Card.TLabelframe")
        log_frame.pack(fill=tk.BOTH, expand=True)
        self.log_box = tk.Text(log_frame, wrap=tk.WORD, height=14, bg="#f8fafc", fg="#1e293b", insertbackground="#0ea5e9", relief=tk.FLAT, font=("Consolas", 9))
        log_scroll = ttk.Scrollbar(log_frame, command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=log_scroll.set)
        self.log_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        preview_frame = ttk.Labelframe(right, text="Preview hasil (Scroll=Zoom, Drag=Pan, DblClick=Reset)", style="Card.TLabelframe")
        preview_frame.pack(fill=tk.X, pady=(8, 0))
        self.preview_canvas = tk.Canvas(preview_frame, bg="#f8fafc", height=300, highlightthickness=0, cursor="hand2")
        self.preview_canvas.pack(fill=tk.X, padx=4, pady=4)
        
        # Bind zoom and pan events
        self.preview_canvas.bind("<MouseWheel>", self._on_zoom)
        self.preview_canvas.bind("<ButtonPress-1>", self._on_pan_start)
        self.preview_canvas.bind("<B1-Motion>", self._on_pan_move)
        self.preview_canvas.bind("<Double-Button-1>", self._on_reset_view)

    def log(self, message: str):
        def _append():
            self.log_box.insert(tk.END, message + "\n")
            self.log_box.see(tk.END)
        self.root.after(0, _append)

    def update_preview(self, image_path: str):
        def _update():
            try:
                from PIL import Image, ImageTk
                # Disable PIL image size limit for large maps
                Image.MAX_IMAGE_PIXELS = None
                
                self.original_image = Image.open(image_path)
                self.current_image_path = image_path
                self._render_preview()
            except ImportError:
                # Fallback to PhotoImage if PIL not available
                try:
                    img = tk.PhotoImage(file=image_path)
                    self.preview_canvas.delete("all")
                    canvas_width = self.preview_canvas.winfo_width() or 600
                    self.preview_canvas.create_image(canvas_width//2, 150, image=img, anchor=tk.CENTER)
                    self.preview_image = img
                except Exception as exc:
                    self.preview_canvas.delete("all")
                    self.preview_canvas.create_text(300, 150, text=f"Gagal memuat: {exc}", fill="#ef4444", font=("Segoe UI", 9))
            except Exception as exc:
                self.preview_canvas.delete("all")
                error_msg = f"Gagal memuat: {str(exc)[:50]}..."
                self.preview_canvas.create_text(300, 150, text=error_msg, fill="#ef4444", font=("Segoe UI", 9))
        self.root.after(0, _update)
    
    def _render_preview(self):
        """Render the preview image with current zoom and pan"""
        if not self.original_image:
            return
        
        try:
            from PIL import Image, ImageTk
            
            canvas_width = self.preview_canvas.winfo_width() or 600
            canvas_height = 300
            
            # Calculate base scaling to fit in canvas
            img_ratio = self.original_image.width / self.original_image.height
            canvas_ratio = canvas_width / canvas_height
            
            if img_ratio > canvas_ratio:
                base_width = canvas_width - 20
                base_height = int(base_width / img_ratio)
            else:
                base_height = canvas_height - 20
                base_width = int(base_height * img_ratio)
            
            # Apply zoom
            new_width = int(base_width * self.zoom_level)
            new_height = int(base_height * self.zoom_level)
            
            img = self.original_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            
            self.preview_canvas.delete("all")
            x = canvas_width // 2 + self.canvas_offset_x
            y = canvas_height // 2 + self.canvas_offset_y
            self.preview_canvas.create_image(x, y, image=photo, anchor=tk.CENTER)
            self.preview_image = photo
        except Exception as exc:
            self.preview_canvas.delete("all")
            self.preview_canvas.create_text(300, 150, text=f"Error rendering: {exc}", fill="#ef4444", font=("Segoe UI", 9))
    
    def _on_zoom(self, event):
        """Handle mouse wheel zoom"""
        if not self.original_image:
            return
        
        # Get zoom factor
        if event.delta > 0:
            zoom_factor = 1.1
        else:
            zoom_factor = 0.9
        
        new_zoom = self.zoom_level * zoom_factor
        
        # Limit zoom range
        if 0.2 <= new_zoom <= 5.0:
            self.zoom_level = new_zoom
            self._render_preview()
    
    def _on_pan_start(self, event):
        """Handle pan start"""
        self.pan_start_x = event.x
        self.pan_start_y = event.y
        self.preview_canvas.configure(cursor="fleur")
    
    def _on_pan_move(self, event):
        """Handle pan move"""
        if not self.original_image:
            return
        
        dx = event.x - self.pan_start_x
        dy = event.y - self.pan_start_y
        
        self.canvas_offset_x += dx
        self.canvas_offset_y += dy
        
        self.pan_start_x = event.x
        self.pan_start_y = event.y
        
        self._render_preview()
    
    def _on_reset_view(self, event):
        """Reset zoom and pan on double click"""
        self.zoom_level = 1.0
        self.canvas_offset_x = 0
        self.canvas_offset_y = 0
        self.preview_canvas.configure(cursor="hand2")
        self._render_preview()

    def _run_selected(self):
        indices = self.listbox.curselection()
        if not indices:
            messagebox.showinfo("Info", "Pilih minimal satu map")
            return
        targets = [MAPS[i] for i in indices]
        self._start_worker(targets)

    def _run_all(self):
        self._start_worker(MAPS)

    def _start_worker(self, targets):
        if getattr(self, "worker", None) and self.worker.is_alive():
            messagebox.showwarning("Sedang berjalan", "Proses sebelumnya belum selesai")
            return

        total = len(targets)
        self.status_var.set(f"Running {total} map(s)...")
        self.current_map_var.set("Menyiapkan...")
        self.progress_var.set(0)
        self.run_selected_btn.state(["disabled"])
        self.run_all_btn.state(["disabled"])

        def worker():
            results = []
            for idx, (name, path) in enumerate(targets, start=1):
                self.root.after(0, lambda n=name: self.current_map_var.set(f"Sedang berjalan: {n}"))
                results.append(test_map_gui(name, path, self.log, self.update_preview))
                progress = (idx / total) * 100
                self.root.after(0, lambda p=progress: self.progress_var.set(p))
            self.root.after(0, lambda: self._finish(results))

        self.worker = threading.Thread(target=worker, daemon=True)
        self.worker.start()

    def _finish(self, results):
        success = sum(1 for r in results if r and r.get("status") == "SUCCESS")
        failed = sum(1 for r in results if r and r.get("status") == "FAILED")
        errors = sum(1 for r in results if r and r.get("status") not in {"SUCCESS", "FAILED"})
        self.log(f"\nSummary: SUCCESS={success}, FAILED={failed}, OTHER={errors}")
        self.status_var.set("Selesai")
        self.current_map_var.set("Belum berjalan")
        self.progress_var.set(100)
        self.run_selected_btn.state(("!disabled",))
        self.run_all_btn.state(("!disabled",))


def main():
    if sys.platform == "win32":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

    root = tk.Tk()
    app = TestAllMapsGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
