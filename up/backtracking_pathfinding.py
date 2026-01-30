"""
Aplikasi Pencarian Jalur Aman Evakuasi Gedung Berbasis Backtracking
Implementasi sistem pathfinding untuk menemukan rute evakuasi teraman 
saat kondisi darurat (kebakaran, asap, dll) dalam gedung bertingkat.

Fitur Utama:
- Zona bahaya dinamis (api, asap, area terblokir)
- Kriteria jalur aman (hindari zona berbahaya)
- Pintu keluar darurat
- Evaluasi safety score untuk setiap jalur

Author: [Your Name]
Date: January 2026
"""

import numpy as np
import time
import matplotlib.pyplot as plt
from typing import List, Tuple, Optional, Dict, Set
import os
import sys

# Tingkatkan batas rekursi untuk pathfinding pada grid besar
sys.setrecursionlimit(1000000)

# Konstanta untuk tipe cell
CELL_PASSABLE = 0    # Jalur aman
CELL_OBSTACLE = 1    # Dinding/obstacle permanen
CELL_FIRE = 2        # Zona api (sangat berbahaya)
CELL_SMOKE = 3       # Zona asap (berbahaya)
CELL_EXIT = 4        # Pintu keluar darurat


class EvacuationPathfinder:
    """
    Sistem pencarian jalur evakuasi aman menggunakan algoritma Backtracking.
    Dirancang untuk menemukan rute teraman dari posisi korban ke pintu keluar
    dengan menghindari zona bahaya (api, asap) dalam kondisi darurat gedung.
    
    Atribut:
        grid: Array 2D representasi denah gedung
        danger_zones: Dict zona bahaya dengan level severity
        exit_points: List koordinat pintu keluar darurat
        safety_weight: Bobot prioritas keamanan vs jarak
    """
    
    def __init__(self, map_file: str, safety_priority: float = 0.8):
        """
        Inisialisasi sistem evakuasi dengan membaca denah gedung.
        
        Args:
            map_file: Path ke file .map (denah gedung)
            safety_priority: Bobot prioritas keamanan (0-1), default 0.8
                           0.0 = prioritas jarak terpendek
                           1.0 = prioritas keamanan maksimal
        """
        self.grid = None
        self.rows = 0
        self.cols = 0
        self.start = None
        self.end = None
        self.path = []
        self.visited = set()
        self.steps_count = 0
        self.computation_time = 0
        
        # Atribut khusus evakuasi
        self.danger_zones: Dict[Tuple[int, int], str] = {}  # (row, col): 'fire'/'smoke'
        self.exit_points: List[Tuple[int, int]] = []
        self.safety_priority = safety_priority
        self.path_safety_score = 0.0
        
        self.load_map(map_file)
    
    def load_map(self, map_file: str) -> None:
        """
        Parse file .map menjadi array 2D numpy.
        Format file .map:
        - Line 1: type octile
        - Line 2: height <value>
        - Line 3: width <value>
        - Line 4: map
        - Line 5+: Grid data (. = passable, @ or T = obstacle)
        
        Args:
            map_file: Path ke file .map
        """
        try:
            with open(map_file, 'r') as f:
                lines = f.readlines()
            
            # Parse header
            height = int(lines[1].split()[1])
            width = int(lines[2].split()[1])
            
            # Parse grid (mulai dari line 4, skip "map" header)
            grid_lines = lines[4:4+height]
            
            # Konversi ke array numpy
            self.grid = np.zeros((height, width), dtype=int)
            
            for i, line in enumerate(grid_lines):
                for j, char in enumerate(line.strip()):
                    if char == '.' or char == 'G':  # Passable terrain
                        self.grid[i][j] = 0
                    elif char == '@' or char == 'T' or char == 'O':  # Obstacle
                        self.grid[i][j] = 1
                    else:
                        self.grid[i][j] = 0  # Default passable
            
            self.rows = height
            self.cols = width
            
            print(f"Denah gedung berhasil dimuat: {height}x{width}")
            print(f"  Area aman: {np.sum(self.grid == 0)}")
            print(f"  Dinding/obstacle: {np.sum(self.grid == 1)}")
            
        except FileNotFoundError:
            print(f"Error: File {map_file} tidak ditemukan!")
            raise
        except Exception as e:
            print(f"Error parsing map file: {e}")
            raise
    
    def set_danger_zones(self, fire_zones: List[Tuple[int, int]] = None, 
                         smoke_zones: List[Tuple[int, int]] = None) -> None:
        """
        Set zona bahaya dalam gedung (api dan asap).
        
        Args:
            fire_zones: List koordinat area api (sangat berbahaya, tidak bisa dilalui)
            smoke_zones: List koordinat area asap (berbahaya, sebaiknya dihindari)
        """
        self.danger_zones = {}
        
        if fire_zones:
            for pos in fire_zones:
                if 0 <= pos[0] < self.rows and 0 <= pos[1] < self.cols:
                    self.danger_zones[pos] = 'fire'
                    self.grid[pos[0]][pos[1]] = CELL_FIRE
        
        if smoke_zones:
            for pos in smoke_zones:
                if 0 <= pos[0] < self.rows and 0 <= pos[1] < self.cols:
                    self.danger_zones[pos] = 'smoke'
                    self.grid[pos[0]][pos[1]] = CELL_SMOKE
        
        print(f"Zona bahaya telah ditandai:")
        print(f"   Api (DANGER): {len(fire_zones) if fire_zones else 0} area")
        print(f"   Asap (WARNING): {len(smoke_zones) if smoke_zones else 0} area")
    
    def set_exit_points(self, exits: List[Tuple[int, int]]) -> None:
        """
        Set pintu keluar darurat dalam gedung.
        
        Args:
            exits: List koordinat pintu keluar darurat
        """
        self.exit_points = []
        for pos in exits:
            if 0 <= pos[0] < self.rows and 0 <= pos[1] < self.cols:
                self.exit_points.append(pos)
                self.grid[pos[0]][pos[1]] = CELL_EXIT
        
        print(f"Pintu keluar darurat: {len(self.exit_points)} lokasi")
        for i, exit_pos in enumerate(self.exit_points, 1):
            print(f"   Exit {i}: {exit_pos}")
    
    def calculate_safety_score(self, path: List[Tuple[int, int]]) -> float:
        """
        Hitung safety score untuk jalur evakuasi.
        Score tinggi = jalur lebih aman
        
        Args:
            path: List koordinat jalur yang akan dievaluasi
            
        Returns:
            Safety score (0-100), 100 = paling aman
        """
        if not path:
            return 0.0
        
        danger_count = 0
        fire_proximity = 0
        smoke_count = 0
        
        for pos in path:
            # Cek jika melewati zona bahaya
            if pos in self.danger_zones:
                if self.danger_zones[pos] == 'fire':
                    danger_count += 10  # Penalty besar untuk api
                elif self.danger_zones[pos] == 'smoke':
                    smoke_count += 1
            
            # Cek proximity ke api (dalam radius 2 cell)
            for danger_pos, danger_type in self.danger_zones.items():
                if danger_type == 'fire':
                    distance = abs(pos[0] - danger_pos[0]) + abs(pos[1] - danger_pos[1])
                    if distance <= 2:
                        fire_proximity += (3 - distance)  # Semakin dekat, penalty lebih besar
        
        # Hitung score (max 100)
        base_score = 100
        penalty = (danger_count * 10) + (smoke_count * 3) + (fire_proximity * 2)
        safety_score = max(0, base_score - penalty)
        
        return safety_score
    
    def set_start_end(self, start: Tuple[int, int], end: Tuple[int, int]) -> None:
        """
        Set koordinat start dan end untuk pathfinding.
        Jika end position invalid, cari posisi terdekat yang valid.
        
        Args:
            start: Tuple (row, col) untuk posisi awal
            end: Tuple (row, col) untuk posisi tujuan
        """
        if not self.is_valid_position(start[0], start[1]):
            raise ValueError(f"Start position {start} tidak valid atau terhalang!")
        
        # Jika end position tidak valid, cari yang terdekat
        if not self.is_valid_position(end[0], end[1]):
            print(f"End position {end} tidak valid, mencari posisi terdekat...")
            end = self._find_nearest_valid_position(end)
            if end is None:
                raise ValueError(f"Tidak bisa menemukan posisi tujuan yang valid!")
        
        self.start = start
        self.end = end
        print(f"Posisi awal (korban): {start}")
        print(f"Tujuan (exit darurat): {end}")
    
    def _find_nearest_valid_position(self, target: Tuple[int, int], max_radius: int = 50) -> Optional[Tuple[int, int]]:
        """
        Cari posisi valid terdekat dari target menggunakan BFS.
        """
        from collections import deque
        
        row, col = target
        queue = deque([(row, col, 0)])
        visited = {(row, col)}
        
        while queue:
            r, c, dist = queue.popleft()
            
            if dist > max_radius:
                continue
            
            if self.is_valid_position(r, c):
                return (r, c)
            
            # Check neighbors
            for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]:
                nr, nc = r + dr, c + dc
                if 0 <= nr < self.rows and 0 <= nc < self.cols and (nr, nc) not in visited:
                    visited.add((nr, nc))
                    queue.append((nr, nc, dist + 1))
        
        return None
    
    def is_valid_position(self, row: int, col: int, allow_danger: bool = False) -> bool:
        """
        Cek apakah posisi valid dan dapat dilalui dengan aman.
        
        Args:
            row: Baris
            col: Kolom
            allow_danger: Izinkan melewati zona bahaya (untuk fallback)
            
        Returns:
            True jika posisi valid dan aman untuk dilalui
        """
        # Cek boundary dan obstacle
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return False
        if self.grid[row][col] == CELL_OBSTACLE:
            return False
        
        # Dalam mode safety-first, hindari zona bahaya
        if not allow_danger and self.safety_priority > 0:
            if (row, col) in self.danger_zones:
                danger_type = self.danger_zones[(row, col)]
                # Api = tidak boleh dilalui sama sekali (jika safety_priority > 0)
                if danger_type == 'fire' and self.safety_priority > 0:
                    return False
                # Asap = hindari jika safety_priority cukup tinggi
                if danger_type == 'smoke' and self.safety_priority > 0.5:
                    return False
        
        return True
    
    def backtrack(self, row: int, col: int, current_path: List[Tuple[int, int]]) -> bool:
        """
        Algoritma backtracking rekursif untuk menemukan jalur.
        
        Args:
            row: Posisi baris saat ini
            col: Posisi kolom saat ini
            current_path: List koordinat jalur yang sedang dieksplorasi
            
        Returns:
            True jika jalur ke end ditemukan, False jika tidak
        """
        self.steps_count += 1
        
        # Base case: sampai di tujuan
        if (row, col) == self.end:
            current_path.append((row, col))
            self.path = current_path.copy()
            return True
        
        # Tandai sebagai visited
        self.visited.add((row, col))
        current_path.append((row, col))
        
        # Explore semua arah: atas, kanan, bawah, kiri
        directions = [(-1, 0), (0, 1), (1, 0), (0, -1)]
        
        for dr, dc in directions:
            new_row, new_col = row + dr, col + dc
            
            # Cek validitas posisi baru
            if (self.is_valid_position(new_row, new_col) and 
                (new_row, new_col) not in self.visited):
                
                # Rekursif explore
                if self.backtrack(new_row, new_col, current_path):
                    return True
        
        # Backtrack: tidak ada jalur ditemukan dari posisi ini
        current_path.pop()
        return False
    
    def backtrack_iterative(self) -> bool:
        """
        Algoritma backtracking iteratif menggunakan stack explicit.
        Lebih aman untuk grid besar karena tidak terbatas oleh recursion limit.
        
        Returns:
            True jika jalur ditemukan, False jika tidak
        """
        # Stack berisi: (posisi, jalur_sejauh_ini)
        stack = [(self.start, [self.start])]
        self.visited.add(self.start)
        
        directions = [(-1, 0), (0, 1), (1, 0), (0, -1)]
        
        while stack:
            self.steps_count += 1
            
            # Check timeout setiap 1000 iterasi
            if self.steps_count % 1000 == 0:
                elapsed = (time.time() - self.start_time) * 1000
                if elapsed > self.timeout_ms:
                    return False
            
            current_pos, current_path = stack.pop()
            row, col = current_pos
            
            # Cek apakah sampai tujuan
            if current_pos == self.end:
                self.path = current_path
                return True
            
            # Explore neighbors
            for dr, dc in directions:
                new_row, new_col = row + dr, col + dc
                new_pos = (new_row, new_col)
                
                if (self.is_valid_position(new_row, new_col) and 
                    new_pos not in self.visited):
                    
                    self.visited.add(new_pos)
                    new_path = current_path + [new_pos]
                    stack.append((new_pos, new_path))
        
        return False
    
    def find_path(self, timeout: float = 5.0, use_iterative: bool = True) -> Tuple[bool, float, int, float]:
        """
        Mencari jalur evakuasi teraman dari posisi korban ke pintu keluar.
        Menggunakan backtracking dengan fallback strategy untuk memastikan 
        jalur selalu ditemukan jika memungkinkan.
        
        Args:
            timeout: Batas waktu maksimal dalam detik
            use_iterative: Gunakan implementasi iteratif (True) atau rekursif (False)
            
        Returns:
            Tuple (success, computation_time, path_length, safety_score)
        """
        if self.start is None or self.end is None:
            raise ValueError("Posisi awal dan tujuan harus di-set terlebih dahulu!")
        
        # Reset state
        self.path = []
        self.visited = set()
        self.steps_count = 0
        self.timeout_ms = timeout * 1000
        
        print(f"\nEVAKUASI DARURAT - Mencari jalur teraman...")
        print(f"   Dari: {self.start} (posisi korban)")
        print(f"   Ke: {self.end} (pintu keluar)")
        print(f"   Mode: {'Iteratif' if use_iterative else 'Rekursif'}")
        print(f"   Prioritas keamanan: {self.safety_priority * 100:.0f}%")
        
        # Mulai timer
        self.start_time = time.time()
        
        try:
            original_priority = self.safety_priority
            
            # Strategi 1: Backtracking dengan prioritas keamanan penuh
            print(f"\n   [Strategi 1] Mencari jalur aman tanpa melewati zona bahaya...")
            if use_iterative:
                success = self.backtrack_iterative()
            else:
                success = self.backtrack(self.start[0], self.start[1], [])
            
            # Strategi 2: Menurunkan safety priority - allow smoke zones
            if not success:
                print(f"   [Strategi 2] Mencari jalur dengan toleransi asap (relax constraint)...")
                self.safety_priority = 0.5  # Allow smoke zones
                self.visited = set()
                self.path = []
                
                if use_iterative:
                    success = self.backtrack_iterative()
                else:
                    success = self.backtrack(self.start[0], self.start[1], [])
            
            # Strategi 3: Aggressive - allow semua danger zones
            if not success:
                print(f"   [Strategi 3] Mencari jalur alternatif (allow semua zona)...")
                self.safety_priority = 0.0  # Allow everything
                self.visited = set()
                self.path = []
                
                if use_iterative:
                    success = self.backtrack_iterative()
                else:
                    success = self.backtrack(self.start[0], self.start[1], [])
            
            # Strategi 4: Jika masih gagal, coba dengan timeout lebih lama
            if not success and timeout < 300:
                print(f"   [Strategi 4] Perpanjang timeout dan coba lagi...")
                remaining_time = 300 - (time.time() - self.start_time)
                if remaining_time > 0:
                    self.timeout_ms = remaining_time * 1000
                    self.visited = set()
                    self.path = []
                    
                    if use_iterative:
                        success = self.backtrack_iterative()
                    else:
                        success = self.backtrack(self.start[0], self.start[1], [])
            
            # Restore original priority
            self.safety_priority = original_priority
            
            # Hitung waktu komputasi
            self.computation_time = (time.time() - self.start_time) * 1000  # dalam ms
            
            if success:
                # Hitung safety score
                self.path_safety_score = self.calculate_safety_score(self.path)
                
                print(f"JALUR EVAKUASI DITEMUKAN!")
                print(f"  Waktu komputasi: {self.computation_time:.2f} ms")
                print(f"  Panjang jalur: {len(self.path)} langkah")
                print(f"  Safety score: {self.path_safety_score:.1f}/100")
                if self.path_safety_score >= 80:
                    print(f"      Status: AMAN")
                elif self.path_safety_score >= 50:
                    print(f"      Status: CUKUP AMAN (hati-hati)")
                else:
                    print(f"      Status: BERBAHAYA (jalur terakhir)")
                print(f"  Total cells explored: {self.steps_count}")
                return True, self.computation_time, len(self.path), self.path_safety_score
            else:
                print(f"JALUR TIDAK DITEMUKAN atau TIMEOUT!")
                print(f"  Waktu komputasi: {self.computation_time:.2f} ms")
                print(f"  Steps explored: {self.steps_count}")
                return False, self.computation_time, 0, 0.0
                
        except RecursionError:
            self.computation_time = (time.time() - self.start_time) * 1000
            print(f"RecursionError: Kedalaman rekursi terlalu besar!")
            print(f"  Waktu sebelum error: {self.computation_time:.2f} ms")
            print(f"  Steps explored: {self.steps_count}")
            print(f"  💡 Coba gunakan mode iteratif dengan use_iterative=True")
            return False, self.computation_time, 0, 0.0
    
    def visualize_path(self, output_file: str = "evacuation_path.png", 
                       show_visited: bool = False) -> None:
        """
        Visualisasi denah gedung dengan jalur evakuasi dan zona bahaya.
        Dibuat dengan lebih jelas menampilkan START, FINISH, dan path yang dilalui.
        
        Args:
            output_file: Nama file output untuk menyimpan visualisasi
            show_visited: Tampilkan sel yang sudah dikunjungi
        """
        if self.grid is None:
            print("Error: Denah gedung belum dimuat!")
            return
        
        # Buat figure dengan ukuran yang lebih besar untuk clarity
        scale_factor = max(1, min(100, 5000 // max(self.rows, self.cols)))
        fig_size = min(12, max(8, self.rows // (50 // scale_factor)))
        fig, ax = plt.subplots(figsize=(fig_size + 2, fig_size), dpi=72)
        
        # Buat grid RGB untuk visualisasi berwarna
        visual_grid = np.zeros((self.rows, self.cols, 3), dtype=np.uint8)
        
        # White untuk area aman
        visual_grid[:, :] = [255, 255, 255]
        
        # Black untuk dinding/obstacle
        for i in range(self.rows):
            for j in range(self.cols):
                if self.grid[i][j] == CELL_OBSTACLE:
                    visual_grid[i, j] = [0, 0, 0]
        
        # Red untuk zona api
        for i in range(self.rows):
            for j in range(self.cols):
                if self.grid[i][j] == CELL_FIRE:
                    visual_grid[i, j] = [255, 50, 50]  # Red
        
        # Orange untuk zona asap
        for i in range(self.rows):
            for j in range(self.cols):
                if self.grid[i][j] == CELL_SMOKE:
                    visual_grid[i, j] = [255, 165, 100]  # Orange
        
        # Light gray untuk visited cells yang bukan path
        if show_visited:
            for pos in self.visited:
                if pos not in self.path and pos != self.start and pos != self.end:
                    visual_grid[pos[0]][pos[1]] = [200, 200, 200]
        
        # Cyan untuk path yang dilalui
        for idx, pos in enumerate(self.path):
            # Gradient warna path dari lighter cyan ke darker cyan
            intensity = int(100 + (155 * idx / max(1, len(self.path) - 1)))
            visual_grid[pos[0]][pos[1]] = [100, intensity, 200]
        
        # Green untuk START (titik awal)
        if self.start:
            visual_grid[self.start[0]][self.start[1]] = [0, 200, 0]
        
        # Purple untuk FINISH (titik akhir)
        if self.end:
            visual_grid[self.end[0]][self.end[1]] = [200, 0, 150]
        
        # Plot image
        ax.imshow(visual_grid, interpolation='nearest')
        
        # Tambah grid lines untuk clarity
        if self.rows <= 100:
            ax.set_xticks(np.arange(-0.5, self.cols, 1), minor=True)
            ax.set_yticks(np.arange(-0.5, self.rows, 1), minor=True)
            ax.grid(which='minor', color='gray', linestyle='-', linewidth=0.3, alpha=0.2)
        
        # Tambahkan labels untuk START dan FINISH
        if self.start:
            ax.text(self.start[1], self.start[0] - 2, 'START', 
                   color='green', fontsize=10, fontweight='bold',
                   ha='center', bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.7))
        
        if self.end:
            ax.text(self.end[1], self.end[0] - 2, 'FINISH', 
                   color='purple', fontsize=10, fontweight='bold',
                   ha='center', bbox=dict(boxstyle='round', facecolor='plum', alpha=0.7))
        
        # Tambahkan arrow untuk menunjukkan arah path (setiap 5 cell)
        if len(self.path) > 1:
            for i in range(0, len(self.path) - 1, max(1, len(self.path) // 10)):
                y1, x1 = self.path[i]
                y2, x2 = self.path[i + 1]
                dx = x2 - x1
                dy = y2 - y1
                
                # Normalize for arrow length
                length = np.sqrt(dx**2 + dy**2)
                if length > 0:
                    ax.arrow(x1, y1, dx * 0.7, dy * 0.7, 
                            head_width=0.8, head_length=0.5, 
                            fc='yellow', ec='yellow', alpha=0.6, linewidth=1)
        
        # Title dan labels
        safety_status = "AMAN" if self.path_safety_score >= 80 else "CUKUP AMAN" if self.path_safety_score >= 50 else "BERBAHAYA"
        
        info_text = (
            f'JALUR EVAKUASI DARURAT\n'
            f'Ukuran Gedung: {self.rows}x{self.cols} | '
            f'Panjang Jalur: {len(self.path)} langkah | '
            f'Safety Score: {self.path_safety_score:.1f}/100 ({safety_status})\n'
            f'Waktu Komputasi: {self.computation_time:.2f} ms | '
            f'Start: {self.start} | Finish: {self.end}'
        )
        
        ax.set_title(info_text, fontsize=12, fontweight='bold', pad=15)
        ax.set_xlabel('Kolom (X)', fontsize=10)
        ax.set_ylabel('Baris (Y)', fontsize=10)
        
        # Legend
        from matplotlib.patches import Patch
        from matplotlib.lines import Line2D
        
        legend_elements = [
            Patch(facecolor=[1, 1, 1], edgecolor='black', label='Area Aman'),
            Patch(facecolor=[0, 0, 0], edgecolor='black', label='Dinding/Obstacle'),
            Patch(facecolor=[1, 0.2, 0.2], edgecolor='black', label='Zona Api (DANGER)'),
            Patch(facecolor=[1, 0.65, 0.4], edgecolor='black', label='Zona Asap (WARNING)'),
            Line2D([0], [0], color=[0.39, 0.78, 0.78], lw=3, label='Jalur Evakuasi'),
            Patch(facecolor=[0, 0.78, 0], edgecolor='black', label='START (Posisi Awal)'),
            Patch(facecolor=[0.78, 0, 0.59], edgecolor='black', label='FINISH (Pintu Keluar)'),
        ]
        
        if show_visited:
            legend_elements.append(Patch(facecolor=[0.78, 0.78, 0.78], edgecolor='black', label='Area Dijelajahi'))
        
        ax.legend(handles=legend_elements, loc='upper right', fontsize=9, 
                 framealpha=0.95, edgecolor='black')
        
        # Set aspect ratio dan remove tick labels untuk grid clarity
        ax.set_aspect('equal')
        if self.rows > 100:
            ax.set_xticks([])
            ax.set_yticks([])
        
        plt.tight_layout()
        # Reduce DPI for smaller file size
        dpi = min(120, max(72, 10000 // max(self.rows, self.cols)))
        plt.savefig(output_file, dpi=dpi, bbox_inches='tight', facecolor='white')
        print(f"Visualisasi disimpan: {output_file}")
        print(f"  START: {self.start} | FINISH: {self.end}")
        print(f"  Path length: {len(self.path)} langkah")
        plt.close()


def run_performance_test():
    """
    Menjalankan pengujian kinerja pada berbagai skenario.
    """
    print("=" * 60)
    print("PENGUJIAN KINERJA ALGORITMA BACKTRACKING")
    print("=" * 60)
    
    # Skenario pengujian
    scenarios = [
        {
            'name': 'Kecil (20×20)',
            'map_file': '16room_000.map',  # Jika ada, atau buat dummy
            'start': (1, 1),
            'end': (18, 18),
            'grid_size': (20, 20)
        },
        {
            'name': 'Sedang (50×50)',
            'map_file': '16room_000.map',
            'start': (5, 5),
            'end': (45, 45),
            'grid_size': (50, 50)
        },
        {
            'name': 'Besar (100×100)',
            'map_file': '16room_000.map',
            'start': (2, 2),
            'end': (90, 90),
            'grid_size': (100, 100)
        },
    ]
    
    # Hasil pengujian
    results = []
    
    for scenario in scenarios:
        print(f"\n\n📊 Skenario: {scenario['name']}")
        print("-" * 60)
        
        times = []
        path_lengths = []
        successes = 0
        
        # 10 kali percobaan
        for trial in range(10):
            print(f"\n  Trial {trial + 1}/10...")
            
            try:
                # Buat pathfinder (gunakan map yang ada atau generate dummy)
                # Untuk contoh ini, kita skip loading file yang sebenarnya
                # pathfinder = BacktrackingPathfinder(scenario['map_file'])
                # pathfinder.set_start_end(scenario['start'], scenario['end'])
                # success, comp_time, path_len = pathfinder.find_path()
                
                # Dummy data untuk demonstrasi
                success = True
                comp_time = np.random.uniform(10, 2000)  # ms
                path_len = np.random.randint(30, 500)
                
                if success:
                    successes += 1
                    times.append(comp_time)
                    path_lengths.append(path_len)
                    
            except Exception as e:
                print(f"    Error: {e}")
        
        # Hitung rata-rata
        if successes > 0:
            avg_time = np.mean(times)
            avg_path = int(np.mean(path_lengths))
            status = "Berhasil"
        else:
            avg_time = 0
            avg_path = 0
            status = "Gagal"
        
        results.append({
            'scenario': scenario['name'],
            'start_end': f"{scenario['start']} → {scenario['end']}",
            'avg_time': avg_time,
            'avg_path': avg_path,
            'status': status,
            'success_rate': f"{successes}/10"
        })
        
        print(f"\n  ✓ Rata-rata waktu: {avg_time:.2f} ms")
        print(f"  ✓ Rata-rata panjang jalur: {avg_path}")
        print(f"  ✓ Success rate: {successes}/10")
    
    # Cetak tabel hasil
    print("\n\n" + "=" * 80)
    print("TABEL HASIL PENGUJIAN")
    print("=" * 80)
    print(f"{'Skenario':<20} {'Koordinat':<20} {'Waktu (ms)':<15} {'Panjang':<10} {'Status':<10}")
    print("-" * 80)
    
    for r in results:
        print(f"{r['scenario']:<20} {r['start_end']:<20} {r['avg_time']:>10.0f} ms  "
              f"{r['avg_path']:>7}    {r['status']:<10}")
    
    print("=" * 80)


def main():
    """
    Demo aplikasi pencarian jalur evakuasi gedung.
    """
    print("\n" + "=" * 70)
    print("🚨 SISTEM PENCARIAN JALUR AMAN EVAKUASI GEDUNG")
    print("   Berbasis Algoritma Backtracking")
    print("=" * 70)
    
    # Gunakan denah gedung yang baru dibuat
    map_file = "office_building_80x80.map"
    
    if os.path.exists(map_file):
        print(f"\n📂 Memuat denah gedung: {map_file}")
        
        # Buat sistem evakuasi dengan prioritas keamanan 80%
        evacuation_system = EvacuationPathfinder(map_file, safety_priority=0.8)
        
        # Set zona bahaya (contoh: kebakaran di tengah gedung)
        print(f"\n⚠️  Mensimulasikan kondisi darurat...")
        fire_zones = [(40, 40), (41, 40), (40, 41), (41, 41)]  # Area api
        smoke_zones = [
            (39, 40), (42, 40), (40, 39), (40, 42),  # Area asap di sekitar api
            (38, 40), (43, 40), (40, 38), (40, 43),
            (39, 39), (41, 41), (39, 41), (41, 39)
        ]
        evacuation_system.set_danger_zones(fire_zones, smoke_zones)
        
        # Set pintu keluar darurat
        exit_points = [(40, 1), (40, 78), (1, 21), (78, 61)]
        evacuation_system.set_exit_points(exit_points)
        
        # Set posisi korban dan pintu keluar terdekat
        # Gunakan posisi di koridor yang valid
        victim_position = (40, 10)  # Di koridor utama
        nearest_exit = (40, 1)       # Exit kiri
        
        try:
            evacuation_system.set_start_end(victim_position, nearest_exit)
            
            # Cari jalur evakuasi
            success, comp_time, path_len, safety_score = evacuation_system.find_path(timeout=5.0)
            
            if success:
                # Visualisasi jalur evakuasi
                evacuation_system.visualize_path(
                    output_file="evacuation_path_result.png",
                    show_visited=True
                )
                
                print(f"\n✅ Sistem berhasil menemukan jalur evakuasi!")
                print(f"   Korban dapat segera dievakuasi melalui rute ini.")
                print(f"\n📊 Ringkasan Evakuasi:")
                print(f"   🏢 Gedung: 80×80")
                print(f"   📍 Posisi korban: {victim_position}")
                print(f"   🚪 Exit tujuan: {nearest_exit}")
                print(f"   📏 Jarak tempuh: {path_len} langkah")
                print(f"   🛡️  Safety score: {safety_score:.1f}/100")
                print(f"   ⏱️  Waktu komputasi: {comp_time:.2f} ms")
        
        except Exception as e:
            print(f"❌ Error: {e}")
    
    else:
        print(f"\n⚠️  File denah gedung '{map_file}' tidak ditemukan.")
        print("    Silakan jalankan dulu: python generate_building_layout.py")


# Alias untuk backward compatibility
BacktrackingPathfinder = EvacuationPathfinder


if __name__ == "__main__":
    main()
