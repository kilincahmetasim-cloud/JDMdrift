import json
import math
import os
import random
import sys
import pygame

pygame.init()
pygame.font.init()

VW, VH, HOR_Y = 960, 540, 202
SEG_LEN, ROAD_W, CAM_DEPTH, CAM_H, DRAW_N = 280.0, 1180.0, 0.96, 360.0, 28
LAP_CHOICES = (1, 2, 3, 5)
TRAFFIC_DENSITY_CHOICES = ("AZ", "ORTA", "YOGUN")
TRAFFIC_DENSITY_COUNTS = {"AZ": 10, "ORTA": 20, "YOGUN": 34}
CAMERA_MODES = ("ARKA", "KAPUT ON", "ICERDEN")
STEP_SCALE = 0.0085
MPS_PER_KMH = 1000.0 / 3600.0
TRACK_TIME_SCALE = 1.0
VISUAL_SCROLL_SCALE = 2.85
SPAWN_SHIELD_SEC = 5.0
CAR_PAGE_SIZE = 6
DEV_UNLOCK_CODE = "7233315002011423"
DEV_EXIT_CODE = "çıkış"
SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pixel_drift_save.json")


def create_display():
    info = pygame.display.Info()
    dw = info.current_w if info.current_w and info.current_w > 0 else VW
    dh = info.current_h if info.current_h and info.current_h > 0 else VH
    for flags in (0, pygame.FULLSCREEN):
        try:
            surf = pygame.display.set_mode((dw, dh), flags)
            sw, sh = surf.get_width(), surf.get_height()
            if sw > 0 and sh > 0:
                return surf, sw, sh
        except pygame.error:
            pass
    surf = pygame.display.set_mode((VW, VH))
    return surf, VW, VH


def clamp(val, lo, hi):
    return lo if val < lo else (hi if val > hi else val)


def set_text_input_active(active, rect=None):
    try:
        if active:
            pygame.key.start_text_input()
            if rect is not None and hasattr(pygame.key, "set_text_input_rect"):
                sx = int((rect.x / float(VW)) * SW)
                sy = int((rect.y / float(VH)) * SH)
                sw_r = max(1, int((rect.w / float(VW)) * SW))
                sh_r = max(1, int((rect.h / float(VH)) * SH))
                pygame.key.set_text_input_rect((sx, sy, sw_r, sh_r))
        else:
            pygame.key.stop_text_input()
    except Exception:
        pass


def make_tone(freq, ms, amp=7500, harmonics=(1.0, 0.35, 0.14), rumble=False):
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        if not pygame.mixer.get_init():
            return None
        sr = 22050
        n = max(16, int(sr * (ms / 1000.0)))
        raw = bytearray()
        rng_s = random.Random(int(freq * 13 + ms))
        for i in range(n):
            t = i / float(sr)
            env = 1.0 - (i / float(n))
            wave = 0.0
            for idx_h, h_amp in enumerate(harmonics, start=1):
                wave += h_amp * math.sin(2.0 * math.pi * freq * idx_h * t)
            if rumble:
                wave += 0.22 * math.sin(2.0 * math.pi * (freq * 0.5) * t) + 0.08 * rng_s.uniform(-1.0, 1.0)
            norm = sum(abs(x) for x in harmonics) + (0.30 if rumble else 0.0)
            sample = int(clamp(wave / max(0.5, norm), -1.0, 1.0) * amp * env)
            raw += sample.to_bytes(2, byteorder="little", signed=True)
        if len(raw) % 2 == 1:
            raw.append(0)
        return pygame.mixer.Sound(buffer=bytes(raw))
    except Exception:
        return None


def play_sfx(snd, vol=1.0):
    if snd is not None:
        try:
            snd.set_volume(clamp(vol, 0.0, 1.0))
            snd.play()
        except Exception:
            pass


screen, SW, SH = create_display()
canvas = pygame.Surface((VW, VH)).convert()
pad_surf = pygame.Surface((132, 160), pygame.SRCALPHA).convert_alpha()
pygame.display.set_caption("PIXEL DRIFT")
clock = pygame.time.Clock()
engine_low_sfx = make_tone(62, 160, amp=7600, harmonics=(1.0, 0.52, 0.25), rumble=True)
engine_mid_sfx = make_tone(128, 125, amp=7800, harmonics=(1.0, 0.45, 0.20), rumble=True)
engine_high_sfx = make_tone(215, 105, amp=8000, harmonics=(1.0, 0.40, 0.16), rumble=False)
shift_sfx = make_tone(340, 75, amp=8500, harmonics=(1.0, 0.30, 0.10), rumble=False)
lap_sfx = make_tone(580, 140, amp=8500, harmonics=(1.0, 0.35, 0.12), rumble=False)
crash_sfx = make_tone(54, 290, amp=9800, harmonics=(1.0, 0.60, 0.35), rumble=True)
buy_sfx = make_tone(740, 120, amp=8500, harmonics=(1.0, 0.35, 0.12), rumble=False)

font_lg = pygame.font.Font(None, 72)
font_md = pygame.font.Font(None, 48)
font_sm = pygame.font.Font(None, 34)
font_xs = pygame.font.Font(None, 26)
font_plate = pygame.font.Font(None, 15)
font_badge = pygame.font.Font(None, 16)

CARS = [
    {"name": "LEON FR 200", "logo": "SEAT", "sub": "LEON", "plate": "16 FR 200", "body": (236, 240, 246), "trim": (212, 34, 42), "top_kmh": 275.0, "t_0_100": 3.8, "price": 0, "kind": "car", "style": "leon_fr", "wheel": "sport", "cockpit": "hatch_sedan"},
    {"name": "GOLF GTI 210", "logo": "VW", "sub": "GOLF", "plate": "34 GTI 210", "body": (238, 242, 246), "trim": (210, 36, 44), "top_kmh": 284.0, "t_0_100": 3.6, "price": 600, "kind": "car", "style": "golf_gti", "wheel": "sport", "cockpit": "hatch_sedan"},
    {"name": "CIVIC VTEC 205", "logo": "HONDA", "sub": "VTEC", "plate": "16 VTC 205", "body": (198, 178, 148), "trim": (28, 32, 40), "top_kmh": 268.0, "t_0_100": 3.9, "price": 1200, "kind": "car", "style": "civic_vtec", "wheel": "classic", "cockpit": "hatch_sedan"},
    {"name": "OCTAVIA RS 220", "logo": "SKODA", "sub": "RS", "plate": "06 RS 220", "body": (128, 136, 148), "trim": (72, 164, 92), "top_kmh": 290.0, "t_0_100": 3.5, "price": 2000, "kind": "car", "style": "octavia_rs", "wheel": "sport", "cockpit": "hatch_sedan"},
    {"name": "PASSAT 2.0 BITDI", "logo": "VW", "sub": "PASSAT", "plate": "34 PST 200", "body": (166, 172, 182), "trim": (210, 216, 226), "top_kmh": 286.0, "t_0_100": 3.4, "price": 3000, "kind": "car", "style": "passat_tdi", "wheel": "classic", "cockpit": "hatch_sedan"},
    {"name": "AUDI S3 QUATTRO", "logo": "AUDI", "sub": "S3", "plate": "34 S3 888", "body": (76, 188, 72), "trim": (22, 24, 30), "top_kmh": 298.0, "t_0_100": 2.9, "price": 4500, "kind": "car", "style": "audi_s3", "wheel": "sport", "cockpit": "hatch_sedan"},
    {"name": "BMW M4", "logo": "BMW", "sub": "M4 CS", "plate": "41 AS 070", "body": (22, 118, 86), "trim": (28, 30, 36), "top_kmh": 335.0, "t_0_100": 2.5, "price": 6500, "kind": "car", "style": "m4_g82", "wheel": "sport", "cockpit": "bmw_m"},
    {"name": "NISSAN GTR", "logo": "NISSAN", "sub": "GT-R", "plate": "34 GTR 034", "body": (24, 92, 198), "trim": (26, 28, 34), "top_kmh": 355.0, "t_0_100": 2.0, "price": 9000, "kind": "car", "style": "gtr_r34", "wheel": "sport", "cockpit": "jdm_supra_gtr"},
    {"name": "SUPRA", "logo": "TOYOTA", "sub": "SUPRA", "plate": "34 SUP 094", "body": (236, 98, 26), "trim": (25, 28, 34), "top_kmh": 310.0, "t_0_100": 2.5, "price": 11500, "kind": "car", "style": "supra_mk4", "wheel": "sport", "cockpit": "jdm_supra_gtr"},
    {"name": "BMW M8", "logo": "BMW", "sub": "M8 COMP", "plate": "34 M8 088", "body": (118, 124, 132), "trim": (24, 26, 32), "top_kmh": 346.0, "t_0_100": 2.2, "price": 14000, "kind": "car", "style": "m8_comp", "wheel": "sport", "cockpit": "bmw_m"},
    {"name": "PORSCHE 911", "logo": "PORSCHE", "sub": "911 GT3", "plate": "34 GT3 911", "body": (236, 240, 244), "trim": (24, 26, 32), "top_kmh": 352.0, "t_0_100": 2.2, "price": 17000, "kind": "car", "style": "porsche_gt3", "wheel": "porsche", "cockpit": "porsche"},
    {"name": "AUDI R8 V10", "logo": "AUDI", "sub": "R8 V10", "plate": "34 R8 010", "body": (74, 96, 118), "trim": (24, 26, 32), "top_kmh": 368.0, "t_0_100": 2.2, "price": 20500, "kind": "car", "style": "r8_v10", "wheel": "hyper", "cockpit": "super_italian"},
    {"name": "MERCEDES AMG GT", "logo": "MERCEDES", "sub": "AMG GT", "plate": "34 SFR 94", "body": (48, 152, 42), "trim": (24, 26, 32), "top_kmh": 364.0, "t_0_100": 2.3, "price": 24000, "kind": "car", "style": "amg_gtr", "wheel": "sport", "cockpit": "bmw_m"},
    {"name": "MCLAREN 570S", "logo": "MCLAREN", "sub": "570S", "plate": "34 MCL 570", "body": (244, 134, 24), "trim": (24, 26, 32), "top_kmh": 366.0, "t_0_100": 2.2, "price": 28000, "kind": "car", "style": "mclaren_570s", "wheel": "hyper", "cockpit": "hyper"},
    {"name": "FERRARI", "logo": "FERRARI", "sub": "F430", "plate": "34 F43 048", "body": (216, 26, 32), "trim": (24, 26, 32), "top_kmh": 380.0, "t_0_100": 1.9, "price": 32500, "kind": "car", "style": "ferrari_f430", "wheel": "hyper", "cockpit": "super_italian"},
    {"name": "MCLAREN 720S", "logo": "MCLAREN", "sub": "720S", "plate": "34 MCL 720", "body": (242, 118, 22), "trim": (24, 26, 32), "top_kmh": 382.0, "t_0_100": 1.9, "price": 37000, "kind": "car", "style": "mclaren_720s", "wheel": "hyper", "cockpit": "hyper"},
    {"name": "LAMBORGHINI", "logo": "LAMBO", "sub": "HURACAN", "plate": "34 LMB 610", "body": (228, 198, 28), "trim": (22, 24, 30), "top_kmh": 390.0, "t_0_100": 1.9, "price": 42000, "kind": "car", "style": "huracan_evo", "wheel": "hyper", "cockpit": "super_italian"},
    {"name": "MCLAREN P1", "logo": "MCLAREN", "sub": "P1", "plate": "34 MCL 001", "body": (198, 204, 212), "trim": (244, 136, 24), "top_kmh": 394.0, "t_0_100": 1.8, "price": 47000, "kind": "car", "style": "mclaren_p1", "wheel": "hyper", "cockpit": "hyper"},
    {"name": "ASTON MARTIN VALKYRIE", "logo": "ASTON", "sub": "VALKYRIE", "plate": "34 AMR 007", "body": (34, 44, 62), "trim": (22, 24, 30), "top_kmh": 402.0, "t_0_100": 1.6, "price": 52000, "kind": "car", "style": "valkyrie", "wheel": "f1", "cockpit": "hyper"},
    {"name": "BUGATTI", "logo": "BUGATTI", "sub": "CHIRON", "plate": "34 BUG 150", "body": (34, 66, 128), "trim": (22, 24, 30), "top_kmh": 455.0, "t_0_100": 1.5, "price": 58000, "kind": "car", "style": "chiron_divo", "wheel": "hyper", "cockpit": "hyper"},
    {"name": "F1 ARACI", "logo": "FIA", "sub": "F1", "plate": "01 FIA 022", "body": (226, 232, 240), "trim": (214, 38, 46), "top_kmh": 412.0, "t_0_100": 1.2, "price": 65000, "kind": "car", "style": "f1_2022", "wheel": "f1", "cockpit": "f1"},
    {"name": "KOENIGSEGG JESKO", "logo": "KOENIG", "sub": "JESKO", "plate": "34 KSG 162", "body": (236, 240, 246), "trim": (98, 178, 52), "top_kmh": 475.0, "t_0_100": 1.4, "price": 72000, "kind": "car", "style": "jesko", "wheel": "hyper", "cockpit": "hyper"},
    {"name": "DUCATI DIAVEL V4 LUX", "logo": "DUCATI", "sub": "DIAVEL", "plate": "34 DVL 004", "body": (196, 28, 36), "trim": (24, 26, 32), "top_kmh": 335.0, "t_0_100": 1.8, "price": 78000, "kind": "moto", "style": "diavel_v4", "wheel": "moto", "cockpit": "moto"},
    {"name": "BMW S1000RR LUX", "logo": "BMW", "sub": "S1000RR", "plate": "34 S1K 100", "body": (236, 240, 246), "trim": (36, 108, 214), "top_kmh": 345.0, "t_0_100": 1.6, "price": 85000, "kind": "moto", "style": "s1000rr", "wheel": "moto", "cockpit": "moto"},
]

MAPS = [
    {"name": "TSUKUBA", "sky": (84, 154, 222), "grass": (58, 96, 56), "road": (48, 50, 58), "real_m": 2045.0, "segs_n": 360, "kind": "tsukuba"},
    {"name": "EBISU HIGASHI", "sky": (88, 158, 224), "grass": (68, 92, 62), "road": (48, 50, 58), "real_m": 2060.0, "segs_n": 360, "kind": "ebisu"},
    {"name": "MOBARA TWIN", "sky": (92, 162, 228), "grass": (52, 88, 54), "road": (48, 50, 58), "real_m": 1200.0, "segs_n": 240, "kind": "mobara"},
    {"name": "FUJI SPEEDWAY", "sky": (82, 148, 216), "grass": (64, 78, 86), "road": (46, 48, 56), "real_m": 4563.0, "segs_n": 720, "kind": "fuji"},
    {"name": "NURBURGRING", "sky": (86, 152, 218), "grass": (46, 86, 50), "road": (46, 48, 54), "real_m": 20832.0, "segs_n": 2200, "kind": "nurburgring"},
    {"name": "OTOBAN", "sky": (86, 154, 222), "grass": (64, 70, 78), "road": (44, 46, 54), "real_m": 15000.0, "segs_n": 600, "kind": "highway"},
]

FOUR_LANE_X = (-0.66, -0.22, 0.22, 0.66)
TRAFFIC_COLORS = [
    (228, 232, 238),
    (238, 196, 48),
    (168, 82, 224),
    (74, 182, 145),
    (224, 92, 68),
    (95, 158, 228),
    (242, 128, 42),
    (58, 198, 196),
    (216, 68, 138),
    (138, 198, 72),
]
TRAFFIC_TYPES = ("sedan", "hatch", "suv", "sport")


def load_progress():
    unlocked = [True] + [False] * (len(CARS) - 1)
    money = 0
    try:
        if os.path.exists(SAVE_PATH):
            with open(SAVE_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                money = max(0, int(data.get("money", 0)))
                saved_u = data.get("unlocked", [])
                if isinstance(saved_u, list) and len(saved_u) == len(CARS):
                    unlocked = [True] + [bool(x) for x in saved_u[1:]]
    except Exception:
        pass
    return money, unlocked


def save_progress(money, unlocked):
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as fh:
            json.dump({"money": int(max(0, money)), "unlocked": [bool(x) for x in unlocked]}, fh)
    except Exception:
        pass


def to_virtual(sx, sy):
    return (sx / max(1.0, float(SW))) * VW, (sy / max(1.0, float(SH))) * VH


def get_track_world_len(mcfg):
    return max(1200.0, float(mcfg.get("real_m", 2000.0)))


def build_track(mcfg):
    n_segs, kind = mcfg["segs_n"], mcfg["kind"]
    if kind == "highway":
        return [(0.0, ((i // 3) % 2) == 0) for i in range(n_segs)]

    raw = []
    for i in range(n_segs):
        t = i / float(max(1, n_segs))
        ang = 2.0 * math.pi * t
        if kind == "tsukuba":
            c = (
                2.2 * math.exp(-((t - 0.14) ** 2) / 0.0028)
                - 2.6 * math.exp(-((t - 0.31) ** 2) / 0.0022)
                + 2.4 * math.exp(-((t - 0.44) ** 2) / 0.0022)
                + 1.5 * math.sin(ang * 2.0 + 0.35)
                + 2.1 * math.exp(-((t - 0.77) ** 2) / 0.0036)
            )
        elif kind == "ebisu":
            c = (
                -2.6 * math.exp(-((t - 0.13) ** 2) / 0.0025)
                + 2.9 * math.exp(-((t - 0.29) ** 2) / 0.0024)
                - 2.4 * math.exp(-((t - 0.49) ** 2) / 0.0030)
                + 2.2 * math.exp(-((t - 0.68) ** 2) / 0.0028)
                + 1.3 * math.cos(ang * 2.0)
            )
        elif kind == "mobara":
            c = (
                1.9 * math.sin(ang * 2.0 + 0.2)
                + 1.7 * math.cos(ang * 4.0)
                - 2.2 * math.exp(-((t - 0.58) ** 2) / 0.0032)
            )
        elif kind == "fuji":
            straight_mask = 1.0 - 0.90 * math.exp(-((t - 0.10) ** 2) / 0.0055)
            c = straight_mask * (
                2.4 * math.exp(-((t - 0.28) ** 2) / 0.0032)
                - 2.0 * math.exp(-((t - 0.48) ** 2) / 0.0038)
                + 2.5 * math.exp(-((t - 0.72) ** 2) / 0.0035)
                + 1.2 * math.sin(ang * 3.0)
            )
        else:
            c = (
                2.1 * math.sin(ang * 6.0)
                + 1.6 * math.cos(ang * 11.0 + 0.25)
                + 1.2 * math.sin(ang * 19.0 - 0.4)
                - 2.3 * math.exp(-((t - 0.38) ** 2) / 0.0022)
                + 2.4 * math.exp(-((t - 0.79) ** 2) / 0.0022)
            )
        raw.append(c)

    target_avg = (2.0 * math.pi) / (n_segs * STEP_SCALE)
    delta = (target_avg - (sum(raw) / float(n_segs))) * 0.65
    return [(c + delta, ((i // 3) % 2) == 0) for i, c in enumerate(raw)]


def create_highway_traffic(span_len, rng, density="ORTA"):
    items = []
    count = TRAFFIC_DENSITY_COUNTS.get(density, 20)
    safe_start = 1800.0
    usable_span = max(2400.0, span_len - safe_start)
    spacing = usable_span / float(max(1, count))
    for idx in range(count):
        lane = FOUR_LANE_X[idx % len(FOUR_LANE_X)]
        kmh_spd = rng.uniform(55.0, 82.0)
        pos = safe_start + idx * spacing + rng.uniform(-120.0, 120.0)
        pos = clamp(pos, safe_start, max(safe_start + 100.0, span_len - 200.0))
        vtype = TRAFFIC_TYPES[idx % len(TRAFFIC_TYPES)]
        items.append({
            "pos": pos,
            "rx": lane,
            "kmh": kmh_spd,
            "is_opp": False,
            "body": TRAFFIC_COLORS[idx % len(TRAFFIC_COLORS)],
            "vtype": vtype,
            "body_len": 120.0,
            "near_done": False,
        })
    return items


def update_highway_traffic(items, span_len, dt):
    for tv in items:
        tv["pos"] = (tv["pos"] + (tv["kmh"] * MPS_PER_KMH * 0.65) * dt) % max(1.0, span_len)


def build_minimap_points(segs, rect, pad=14):
    pts_raw = []
    x = y = 0.0
    yaw = -math.pi * 0.5
    for curve, _ in segs:
        yaw += curve * STEP_SCALE
        x += math.cos(yaw)
        y += math.sin(yaw)
        pts_raw.append((x, y))
    if len(pts_raw) < 2:
        return []

    xs, ys = [p[0] for p in pts_raw], [p[1] for p in pts_raw]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    span_x, span_y = max(1e-5, max_x - min_x), max(1e-5, max_y - min_y)
    iw, ih = max(1.0, rect.w - pad * 2), max(1.0, rect.h - pad * 2)
    scale = min(iw / span_x, ih / span_y)
    ox = rect.x + pad + (iw - span_x * scale) * 0.5
    oy = rect.y + pad + (ih - span_y * scale) * 0.5

    stride = max(1, len(pts_raw) // 64)
    sampled = pts_raw[::stride]
    if sampled[-1] != pts_raw[-1]:
        sampled.append(pts_raw[-1])
    return [(ox + (px - min_x) * scale, oy + (py - min_y) * scale) for px, py in sampled]


def draw_minimap(rect, pts, lap_pos, lap_len):
    pygame.draw.rect(canvas, (16, 20, 30), rect, border_radius=10)
    pygame.draw.rect(canvas, (225, 232, 245), rect, 2, border_radius=10)
    if len(pts) < 2:
        return
    pygame.draw.lines(canvas, (165, 178, 198), True, pts, 3)
    pygame.draw.circle(canvas, (90, 220, 120), (int(pts[0][0]), int(pts[0][1])), 4)
    p_norm = clamp(lap_pos / max(1.0, lap_len), 0.0, 0.9999)
    car_pt = pts[int(p_norm * len(pts)) % len(pts)]
    pygame.draw.circle(canvas, (255, 210, 65), (int(car_pt[0]), int(car_pt[1])), 6)


def draw_highway_hud_panel(rect, score, elapsed_s, weave_s, money, cam_mode):
    pygame.draw.rect(canvas, (16, 20, 30), rect, border_radius=10)
    pygame.draw.rect(canvas, (225, 232, 245), rect, 2, border_radius=10)

    s_lbl = font_xs.render(f"SKOR: {score}", True, (255, 215, 70))
    t_lbl = font_xs.render(f"SURE: {elapsed_s:04.1f}s", True, (240, 244, 250))
    w_lbl = font_xs.render(f"MAKAS: {weave_s:04.1f}s", True, (125, 225, 255))
    m_lbl = font_xs.render(f"PARA: ${money}", True, (115, 245, 150))
    c_lbl = font_badge.render(f"KAM: {cam_mode}", True, (255, 195, 95))

    canvas.blit(s_lbl, (rect.x + 12, rect.y + 6))
    canvas.blit(t_lbl, (rect.x + 12, rect.y + 28))
    canvas.blit(w_lbl, (rect.x + 12, rect.y + 50))
    canvas.blit(m_lbl, (rect.x + 12, rect.y + 72))
    canvas.blit(c_lbl, (rect.x + 12, rect.y + 96))


def draw_button(rect, text, font, bg_col):
    pygame.draw.rect(canvas, bg_col, rect, border_radius=10)
    pygame.draw.rect(canvas, (240, 244, 250), rect, 2, border_radius=10)
    lbl = font.render(text, True, (255, 255, 255))
    canvas.blit(lbl, lbl.get_rect(center=rect.center))


def draw_car_choice_card(rect, car_cfg, selected, is_unlocked, can_afford):
    bg = (32, 38, 52) if selected else (24, 28, 38)
    border = (255, 215, 70) if selected else ((95, 106, 126) if is_unlocked else (130, 62, 62))
    pygame.draw.rect(canvas, bg, rect, border_radius=8)
    pygame.draw.rect(canvas, border, rect, 2 if selected else 1, border_radius=8)

    tag = "MOTOR" if car_cfg.get("kind") == "moto" else "ARAC"
    name_col = (255, 215, 70) if selected else ((240, 244, 250) if is_unlocked else (185, 192, 204))
    name_lbl = font_badge.render(f"[{tag}] {car_cfg['name']}", True, name_col)
    canvas.blit(name_lbl, (rect.x + 8, rect.y + 7))

    if is_unlocked:
        sub_txt = "SECILI" if selected else "ACIK"
        sub_col = (120, 245, 155)
    else:
        sub_txt = f"${car_cfg['price']}"
        sub_col = (120, 245, 155) if can_afford else (255, 105, 105)
    sub_lbl = font_badge.render(sub_txt, True, sub_col)
    canvas.blit(sub_lbl, (rect.right - sub_lbl.get_width() - 8, rect.y + 7))

    spec_lbl = font_badge.render(f"TOP {int(car_cfg['top_kmh'])} | 0-100 {car_cfg['t_0_100']}s", True, (175, 185, 202))
    canvas.blit(spec_lbl, (rect.x + 8, rect.y + 30))


def draw_text_choice(rect, text, font, selected):
    col = (255, 215, 70) if selected else (185, 194, 210)
    lbl = font.render(text, True, col)
    canvas.blit(lbl, lbl.get_rect(center=rect.center))
    if selected:
        pygame.draw.line(canvas, col, (rect.x + 6, rect.bottom - 3), (rect.right - 6, rect.bottom - 3), 3)


def draw_pause_button(rect):
    pygame.draw.rect(canvas, (20, 24, 34), rect, border_radius=10)
    pygame.draw.rect(canvas, (235, 240, 248), rect, 2, border_radius=10)
    bw, bh = max(5, rect.w // 6), max(16, rect.h // 2)
    cy = rect.centery - bh // 2
    pygame.draw.rect(canvas, (255, 255, 255), (rect.centerx - bw - 5, cy, bw, bh))
    pygame.draw.rect(canvas, (255, 255, 255), (rect.centerx + 5, cy, bw, bh))


def draw_control_pad(rect, text, font, active, kind="dir"):
    pad_surf.fill((0, 0, 0, 0))
    local_rect = pygame.Rect(10, 10, rect.w, rect.h)
    fill_col = (44, 48, 56, 175) if active else (24, 28, 36, 52)
    border_col = (195, 202, 214, 210) if active else (235, 240, 248, 125)
    txt_col = (245, 248, 255, 235) if active else (245, 248, 255, 155)

    pygame.draw.rect(pad_surf, fill_col, local_rect, border_radius=12)
    pygame.draw.rect(pad_surf, border_col, local_rect, 2, border_radius=12)

    if kind == "gas":
        pw, ph = 42, 74
        px = local_rect.centerx - pw // 2
        py = local_rect.centery - ph // 2
        pygame.draw.rect(pad_surf, (18, 20, 26, 165 if active else 65), (px, py, pw, ph), border_radius=6)
        pygame.draw.rect(pad_surf, border_col, (px, py, pw, ph), 2, border_radius=6)
    elif kind == "brake":
        pw, ph = 66, 48
        px = local_rect.centerx - pw // 2
        py = local_rect.centery - ph // 2
        pygame.draw.rect(pad_surf, (18, 20, 26, 165 if active else 65), (px, py, pw, ph), border_radius=7)
        pygame.draw.rect(pad_surf, border_col, (px, py, pw, ph), 2, border_radius=7)
    else:
        lbl = font.render(text, True, txt_col)
        pad_surf.blit(lbl, lbl.get_rect(center=local_rect.center))

    canvas.blit(pad_surf, (rect.x - 10, rect.y - 10))


def draw_kmh_gauge(cur_kmh, top_kmh, gear, anchor_x=80, anchor_y=80, compact=False):
    rad = 36 if compact else 58
    cx, cy = anchor_x, anchor_y
    r_val = clamp(cur_kmh / max(1.0, top_kmh), 0.0, 1.0)
    pygame.draw.circle(canvas, (16, 20, 30), (cx, cy), rad)
    pygame.draw.circle(canvas, (225, 232, 245), (cx, cy), rad, 2 if compact else 3)
    for i in range(7):
        fr = i / 6.0
        ang = math.radians(225.0 - fr * 270.0)
        t_col = (240, 75, 75) if fr > 0.75 else (220, 226, 238)
        pygame.draw.line(
            canvas, t_col,
            (cx + math.cos(ang) * (rad - (8 if compact else 13)), cy - math.sin(ang) * (rad - (8 if compact else 13))),
            (cx + math.cos(ang) * (rad - (3 if compact else 5)), cy - math.sin(ang) * (rad - (3 if compact else 5))), 2,
        )
    n_ang = math.radians(225.0 - r_val * 270.0)
    pygame.draw.line(canvas, (255, 65, 65), (cx, cy), (cx + math.cos(n_ang) * (rad - (8 if compact else 13)), cy - math.sin(n_ang) * (rad - (8 if compact else 13))), 3)
    pygame.draw.circle(canvas, (255, 210, 65), (cx, cy), 4 if compact else 6)
    spd_f = font_badge if compact else font_xs
    gear_f = font_badge
    spd_lbl = spd_f.render(f"{int(cur_kmh)} KM/H", True, (255, 255, 255))
    gear_lbl = gear_f.render(f"V{gear}", True, (255, 210, 65))
    canvas.blit(spd_lbl, spd_lbl.get_rect(center=(cx, cy + (18 if compact else 30))))
    canvas.blit(gear_lbl, gear_lbl.get_rect(center=(cx, cy - (15 if compact else 25))))


def draw_tr_plate(cx, cy, plate_txt="16 AS 2026"):
    pw, ph = 52, 12
    x0 = int(cx - pw // 2)
    y0 = int(cy - ph // 2)
    rect = pygame.Rect(x0, y0, pw, ph)
    pygame.draw.rect(canvas, (246, 248, 252), rect, border_radius=2)
    pygame.draw.rect(canvas, (26, 78, 178), (x0, y0, 9, ph), border_top_left_radius=2, border_bottom_left_radius=2)
    tr_lbl = pygame.font.Font(None, 11).render("TR", True, (255, 255, 255))
    canvas.blit(tr_lbl, tr_lbl.get_rect(center=(x0 + 4, y0 + ph // 2)))
    pygame.draw.rect(canvas, (18, 22, 30), rect, 1, border_radius=2)
    txt = font_plate.render(plate_txt, True, (18, 20, 28))
    canvas.blit(txt, txt.get_rect(center=(x0 + 9 + (pw - 9) // 2, y0 + ph // 2)))


def draw_car_logo(cx, cy, cfg, trim, hi):
    logo_txt = cfg.get("logo", "")
    style = cfg.get("style", "coupe")
    lx, ly = int(cx), int(cy)
    silver = (232, 236, 242)
    dark_badge = (20, 23, 30)

    if logo_txt == "SEAT":
        pygame.draw.polygon(canvas, dark_badge, [(lx - 9, ly - 5), (lx + 9, ly - 5), (lx + 6, ly + 5), (lx - 6, ly + 5)])
        pygame.draw.line(canvas, silver, (lx - 5, ly + 2), (lx + 5, ly - 2), 2)
        pygame.draw.line(canvas, silver, (lx - 4, ly - 2), (lx + 2, ly - 2), 1)
    elif logo_txt == "VW":
        pygame.draw.circle(canvas, dark_badge, (lx, ly), 6)
        pygame.draw.circle(canvas, silver, (lx, ly), 6, 1)
        pygame.draw.line(canvas, silver, (lx - 4, ly - 3), (lx - 1, ly + 3), 1)
        pygame.draw.line(canvas, silver, (lx - 1, ly + 3), (lx, ly - 1), 1)
        pygame.draw.line(canvas, silver, (lx, ly - 1), (lx + 1, ly + 3), 1)
        pygame.draw.line(canvas, silver, (lx + 1, ly + 3), (lx + 4, ly - 3), 1)
    elif logo_txt == "HONDA":
        pygame.draw.rect(canvas, dark_badge, (lx - 6, ly - 6, 12, 12), border_radius=2)
        pygame.draw.rect(canvas, silver, (lx - 6, ly - 6, 12, 12), 1, border_radius=2)
        pygame.draw.line(canvas, silver, (lx - 3, ly - 3), (lx - 3, ly + 3), 1)
        pygame.draw.line(canvas, silver, (lx + 3, ly - 3), (lx + 3, ly + 3), 1)
        pygame.draw.line(canvas, silver, (lx - 3, ly), (lx + 3, ly), 1)
    elif logo_txt == "SKODA":
        pygame.draw.circle(canvas, dark_badge, (lx, ly), 6)
        pygame.draw.circle(canvas, (118, 198, 124), (lx, ly), 6, 1)
        pygame.draw.polygon(canvas, (118, 198, 124), [(lx - 4, ly + 2), (lx, ly - 4), (lx + 4, ly + 2), (lx, ly)])
        pygame.draw.circle(canvas, (118, 198, 124), (lx - 2, ly - 2), 1)
    elif logo_txt == "AUDI":
        for i_r in range(4):
            pygame.draw.circle(canvas, dark_badge, (lx - 9 + i_r * 6, ly), 4)
            pygame.draw.circle(canvas, silver, (lx - 9 + i_r * 6, ly), 4, 1)
    elif logo_txt == "BMW":
        pygame.draw.circle(canvas, dark_badge, (lx, ly), 6)
        pygame.draw.circle(canvas, silver, (lx, ly), 6, 1)
        pygame.draw.line(canvas, (52, 148, 235), (lx - 5, ly), (lx, ly), 2)
        pygame.draw.line(canvas, (52, 148, 235), (lx, ly - 5), (lx, ly), 2)
        pygame.draw.line(canvas, (52, 148, 235), (lx, ly), (lx + 5, ly), 2)
        pygame.draw.line(canvas, (52, 148, 235), (lx, ly), (lx, ly + 5), 2)
    elif logo_txt == "NISSAN":
        pygame.draw.circle(canvas, dark_badge, (lx, ly), 6)
        pygame.draw.circle(canvas, silver, (lx, ly), 6, 1)
        pygame.draw.rect(canvas, silver, (lx - 8, ly - 2, 16, 4), border_radius=1)
        pygame.draw.rect(canvas, dark_badge, (lx - 7, ly - 1, 14, 2))
    elif logo_txt == "TOYOTA":
        pygame.draw.ellipse(canvas, dark_badge, (lx - 8, ly - 5, 16, 10))
        pygame.draw.ellipse(canvas, silver, (lx - 8, ly - 5, 16, 10), 1)
        pygame.draw.ellipse(canvas, silver, (lx - 6, ly - 4, 12, 8), 1)
        pygame.draw.ellipse(canvas, silver, (lx - 3, ly - 5, 6, 10), 1)
    elif logo_txt == "PORSCHE":
        pygame.draw.polygon(canvas, (238, 212, 92), [(lx - 6, ly - 6), (lx + 6, ly - 6), (lx + 5, ly + 2), (lx, ly + 6), (lx - 5, ly + 2)])
        pygame.draw.line(canvas, (205, 36, 42), (lx - 4, ly - 4), (lx + 4, ly), 1)
        pygame.draw.line(canvas, (205, 36, 42), (lx + 4, ly - 4), (lx - 4, ly), 1)
    elif logo_txt == "MERCEDES":
        pygame.draw.circle(canvas, dark_badge, (lx, ly), 6)
        pygame.draw.circle(canvas, silver, (lx, ly), 6, 1)
        pygame.draw.line(canvas, silver, (lx, ly), (lx, ly - 5), 1)
        pygame.draw.line(canvas, silver, (lx, ly), (lx - 4, ly + 4), 1)
        pygame.draw.line(canvas, silver, (lx, ly), (lx + 4, ly + 4), 1)
    elif logo_txt == "MCLAREN":
        pygame.draw.polygon(canvas, dark_badge, [(lx - 9, ly + 2), (lx + 2, ly - 4), (lx + 9, ly - 2), (lx + 1, ly + 1)])
        pygame.draw.line(canvas, (245, 134, 26), (lx - 7, ly + 2), (lx + 7, ly - 2), 1)
    elif logo_txt == "FERRARI":
        pygame.draw.rect(canvas, (238, 214, 88), (lx - 6, ly - 6, 12, 12), border_radius=2)
        pygame.draw.rect(canvas, dark_badge, (lx - 6, ly - 6, 12, 12), 1, border_radius=2)
        pygame.draw.line(canvas, (22, 24, 28), (lx - 2, ly + 4), (lx + 2, ly - 3), 2)
    elif logo_txt == "LAMBO":
        pygame.draw.polygon(canvas, (236, 208, 76), [(lx - 6, ly - 6), (lx + 6, ly - 6), (lx + 5, ly + 2), (lx, ly + 6), (lx - 5, ly + 2)])
        pygame.draw.line(canvas, dark_badge, (lx - 3, ly + 2), (lx + 3, ly - 3), 2)
    elif logo_txt == "ASTON":
        pygame.draw.rect(canvas, (44, 118, 86), (lx - 11, ly - 4, 22, 8), border_radius=2)
        pygame.draw.rect(canvas, silver, (lx - 11, ly - 4, 22, 8), 1, border_radius=2)
        pygame.draw.line(canvas, silver, (lx - 8, ly), (lx + 8, ly), 2)
    elif logo_txt == "BUGATTI":
        pygame.draw.ellipse(canvas, dark_badge, (lx - 10, ly - 6, 20, 12))
        pygame.draw.ellipse(canvas, (218, 38, 46), (lx - 10, ly - 6, 20, 12), 1)
        pygame.draw.line(canvas, silver, (lx - 6, ly - 2), (lx + 6, ly - 2), 1)
    elif logo_txt == "FIA":
        pygame.draw.rect(canvas, dark_badge, (lx - 9, ly - 5, 18, 10), border_radius=2)
        pygame.draw.line(canvas, (52, 168, 235), (lx - 7, ly), (lx + 7, ly), 2)
    elif logo_txt == "KOENIG":
        pygame.draw.polygon(canvas, dark_badge, [(lx - 6, ly - 6), (lx + 6, ly - 6), (lx + 5, ly + 2), (lx, ly + 6), (lx - 5, ly + 2)])
        pygame.draw.polygon(canvas, (238, 212, 88), [(lx - 3, ly + 3), (lx, ly - 3), (lx + 3, ly + 3)], 1)
    elif logo_txt == "DUCATI":
        pygame.draw.rect(canvas, (198, 28, 36), (lx - 11, ly - 4, 22, 8), border_radius=2)
        pygame.draw.rect(canvas, silver, (lx - 11, ly - 4, 22, 8), 1, border_radius=2)
        pygame.draw.line(canvas, silver, (lx - 7, ly), (lx + 7, ly), 2)

    sub_badge = cfg.get("sub", "")
    if sub_badge and style not in ("leon_fr", "golf_gti", "civic_vtec", "octavia_rs", "passat_tdi", "audi_s3"):
        sl = pygame.font.Font(None, 11).render(sub_badge, True, (232, 236, 242))
        canvas.blit(sl, sl.get_rect(center=(lx, ly + 11)))


def draw_cabin_and_glass(px, py, cs, body, roof_w=78, roof_h=17, glass_w=58, glass_h=9, wiper=False, fin=False):
    top_y = py - 17 - roof_h
    rx = px + cs
    if fin:
        pygame.draw.polygon(canvas, body, [(rx - 2, top_y - 6), (rx + 3, top_y - 6), (rx + 5, top_y), (rx - 4, top_y)])
    pygame.draw.polygon(
        canvas,
        body,
        [
            (rx - roof_w // 2 - 6, py - 16),
            (rx - roof_w // 2 + 8, top_y),
            (rx + roof_w // 2 - 8, top_y),
            (rx + roof_w // 2 + 6, py - 16),
        ],
    )
    gy = top_y + 3
    pygame.draw.polygon(
        canvas,
        (16, 20, 30),
        [
            (rx - glass_w // 2 - 2, gy + glass_h),
            (rx - glass_w // 2 + 4, gy),
            (rx + glass_w // 2 - 4, gy),
            (rx + glass_w // 2 + 2, gy + glass_h),
        ],
    )
    if wiper:
        pygame.draw.line(canvas, (25, 28, 34), (rx + 4, gy + glass_h - 1), (rx + glass_w // 2 - 6, gy + 3), 2)
    pygame.draw.line(canvas, (96, 118, 148), (rx - glass_w // 2 + 7, gy + 2), (rx - 4, gy + glass_h - 2), 1)


def draw_wheels_rear(px, py, half_w, wh_w=20, wh_h=12):
    bot_y = py + 15
    pygame.draw.rect(canvas, (16, 18, 22), (px - half_w, bot_y, wh_w, wh_h), border_radius=3)
    pygame.draw.rect(canvas, (16, 18, 22), (px + half_w - wh_w, bot_y, wh_w, wh_h), border_radius=3)


def draw_rear_wing(px, py, cs, span_w, top_y, body, trim, gt_wing=False):
    rx = px + cs // 2
    if gt_wing:
        pygame.draw.rect(canvas, (22, 24, 30), (rx - span_w // 2 + 12, top_y + 3, 5, max(4, (py - 16) - (top_y + 3))))
        pygame.draw.rect(canvas, (22, 24, 30), (rx + span_w // 2 - 17, top_y + 3, 5, max(4, (py - 16) - (top_y + 3))))
        pygame.draw.rect(canvas, (24, 27, 34), (rx - span_w // 2, top_y, span_w, 5), border_radius=2)
        pygame.draw.line(canvas, trim, (rx - span_w // 2 + 2, top_y), (rx + span_w // 2 - 2, top_y), 1)
    else:
        pygame.draw.polygon(
            canvas,
            body,
            [
                (rx - span_w // 2, top_y + 3),
                (rx - span_w // 2 + 6, top_y),
                (rx + span_w // 2 - 6, top_y),
                (rx + span_w // 2, top_y + 3),
            ],
        )


def draw_diffuser_and_exhaust(px, py, wide, style, body=(236, 240, 246), trim=(22, 24, 30), carbon=(20, 22, 28), metal=(198, 204, 216)):
    bot_y = py + 14
    if style == "m4_g82":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 4, bot_y - 3), (px + wide - 4, bot_y - 3), (px + wide - 10, bot_y + 4), (px - wide + 10, bot_y + 4)])
        for fx in (-44, -18, 18, 44):
            pygame.draw.rect(canvas, (12, 14, 18), (px + fx - 2, bot_y - 2, 4, 6))
        for ex_x in (-52, -36, 36, 52):
            pygame.draw.circle(canvas, (14, 16, 20), (px + ex_x, bot_y + 2), 6)
            pygame.draw.circle(canvas, metal, (px + ex_x, bot_y + 2), 6, 1)
    elif style == "gtr_r34":
        pygame.draw.rect(canvas, carbon, (px - wide + 8, bot_y - 1, (wide - 8) * 2, 5), border_radius=1)
        for fx in (-48, -24, 0, 24, 48):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 1, 3, 6))
        pygame.draw.circle(canvas, (14, 16, 20), (px - 44, bot_y + 2), 7)
        pygame.draw.circle(canvas, metal, (px - 44, bot_y + 2), 7, 2)
    elif style == "supra_mk4":
        pygame.draw.rect(canvas, carbon, (px - wide + 10, bot_y, (wide - 10) * 2, 4), border_radius=1)
        pygame.draw.ellipse(canvas, (16, 18, 22), (px - 56, bot_y + 1, 16, 5))
        pygame.draw.ellipse(canvas, metal, (px - 56, bot_y + 1, 16, 5), 1)
    elif style == "m8_comp":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 6, bot_y - 2), (px + wide - 6, bot_y - 2), (px + wide - 12, bot_y + 4), (px - wide + 12, bot_y + 4)])
        for fx in (-36, 0, 36):
            pygame.draw.rect(canvas, (12, 14, 18), (px + fx - 2, bot_y - 2, 4, 6))
        for ex_x in (-60, -44, 44, 60):
            pygame.draw.circle(canvas, (14, 16, 20), (px + ex_x, bot_y + 2), 6)
            pygame.draw.circle(canvas, metal, (px + ex_x, bot_y + 2), 6, 1)
    elif style == "porsche_gt3":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 6, bot_y - 3), (px + wide - 6, bot_y - 3), (px + wide - 14, bot_y + 5), (px - wide + 14, bot_y + 5)])
        for fx in (-42, -20, 20, 42):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 2, 4, 7))
        for ex_x in (-10, 10):
            pygame.draw.circle(canvas, (14, 16, 20), (px + ex_x, bot_y + 2), 7)
            pygame.draw.circle(canvas, metal, (px + ex_x, bot_y + 2), 7, 1)
    elif style == "r8_v10":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 4, bot_y - 3), (px + wide - 4, bot_y - 3), (px + wide - 10, bot_y + 4), (px - wide + 10, bot_y + 4)])
        for fx in (-32, 0, 32):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 3, bot_y - 2, 6, 6))
        for ex_x in (-56, 56):
            pygame.draw.ellipse(canvas, (14, 16, 20), (px + ex_x - 11, bot_y - 1, 22, 7))
            pygame.draw.ellipse(canvas, metal, (px + ex_x - 11, bot_y - 1, 22, 7), 1)
    elif style == "amg_gtr":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 5, bot_y - 2), (px + wide - 5, bot_y - 2), (px + wide - 11, bot_y + 4), (px - wide + 11, bot_y + 4)])
        for fx in (-34, 34):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 2, 4, 6))
        pygame.draw.rect(canvas, (16, 18, 22), (px - 10, bot_y + 1, 20, 5), border_radius=1)
        pygame.draw.rect(canvas, metal, (px - 10, bot_y + 1, 20, 5), 1, border_radius=1)
    elif style in ("mclaren_570s", "mclaren_720s"):
        pygame.draw.polygon(canvas, carbon, [(px - wide + 4, bot_y - 4), (px + wide - 4, bot_y - 4), (px + wide - 12, bot_y + 5), (px - wide + 12, bot_y + 5)])
        for fx in (-44, -20, 20, 44):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 3, 4, 8))
        for ex_x in (-62, 62):
            pygame.draw.ellipse(canvas, (14, 16, 20), (px + ex_x - 9, bot_y - 2, 18, 6))
            pygame.draw.ellipse(canvas, metal, (px + ex_x - 9, bot_y - 2, 18, 6), 1)
    elif style == "ferrari_f430":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 6, bot_y - 3), (px + wide - 6, bot_y - 3), (px + wide - 12, bot_y + 4), (px - wide + 12, bot_y + 4)])
        for fx in (-24, -8, 8, 24):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 2, 4, 6))
        for ex_x in (-58, -44, 44, 58):
            pygame.draw.circle(canvas, (14, 16, 20), (px + ex_x, bot_y + 2), 5)
            pygame.draw.circle(canvas, metal, (px + ex_x, bot_y + 2), 5, 1)
    elif style == "huracan_evo":
        pygame.draw.polygon(canvas, body, [(px - wide + 6, bot_y - 4), (px + wide - 6, bot_y - 4), (px + wide - 14, bot_y + 5), (px - wide + 14, bot_y + 5)])
        for fx in (-44, -20, 20, 44):
            pygame.draw.rect(canvas, (14, 16, 20), (px + fx - 2, bot_y - 3, 4, 8))
        for ex_x in (-30, 30):
            pygame.draw.circle(canvas, (14, 16, 20), (px + ex_x, py + 3), 7)
            pygame.draw.circle(canvas, metal, (px + ex_x, py + 3), 7, 2)
    elif style == "mclaren_p1":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 4, bot_y - 5), (px + wide - 4, bot_y - 5), (px + wide - 12, bot_y + 6), (px - wide + 12, bot_y + 6)])
        for fx in (-48, -24, 0, 24, 48):
            pygame.draw.line(canvas, trim, (px + fx, bot_y - 4), (px + fx, bot_y + 6), 2)
        pygame.draw.rect(canvas, (14, 16, 20), (px - 22, py - 5, 44, 7), border_radius=2)
        pygame.draw.rect(canvas, metal, (px - 22, py - 5, 44, 7), 1, border_radius=2)
    elif style == "valkyrie":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 2, bot_y - 5), (px + wide - 2, bot_y - 5), (px + wide - 10, bot_y + 7), (px - wide + 10, bot_y + 7)])
        for fx in (-54, -28, 28, 54):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 4, 4, 10))
        pygame.draw.rect(canvas, (16, 18, 22), (px - 10, py + 1, 20, 9), border_radius=2)
        pygame.draw.rect(canvas, metal, (px - 10, py + 1, 20, 9), 1, border_radius=2)
    elif style == "chiron_divo":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 6, bot_y - 3), (px + wide - 6, bot_y - 3), (px + wide - 14, bot_y + 4), (px - wide + 14, bot_y + 4)])
        for fx in (-36, -12, 12, 36):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 2, 4, 6))
        for ex_x in (-16, 16):
            pygame.draw.polygon(canvas, (18, 20, 26), [(px + ex_x - 12, bot_y - 2), (px + ex_x + 12, bot_y - 2), (px + ex_x + 9, bot_y + 4), (px + ex_x - 9, bot_y + 4)])
            pygame.draw.polygon(canvas, metal, [(px + ex_x - 12, bot_y - 2), (px + ex_x + 12, bot_y - 2), (px + ex_x + 9, bot_y + 4), (px + ex_x - 9, bot_y + 4)], 1)
    elif style == "f1_2022":
        pygame.draw.polygon(canvas, carbon, [(px - 46, bot_y - 4), (px + 46, bot_y - 4), (px + 54, bot_y + 6), (px - 54, bot_y + 6)])
        for fx in (-34, -18, 18, 34):
            pygame.draw.rect(canvas, (12, 14, 18), (px + fx - 2, bot_y - 3, 4, 8))
        pygame.draw.circle(canvas, (16, 18, 22), (px, py - 9), 8)
        pygame.draw.circle(canvas, metal, (px, py - 9), 8, 2)
    elif style == "jesko":
        pygame.draw.polygon(canvas, carbon, [(px - wide + 4, bot_y - 4), (px + wide - 4, bot_y - 4), (px + wide - 12, bot_y + 6), (px - wide + 12, bot_y + 6)])
        for fx in (-46, -22, 22, 46):
            pygame.draw.rect(canvas, (10, 12, 16), (px + fx - 2, bot_y - 3, 4, 9))
        pygame.draw.rect(canvas, trim, (px - 48, bot_y + 2, 10, 3))
        pygame.draw.rect(canvas, trim, (px + 38, bot_y + 2, 10, 3))
        pygame.draw.rect(canvas, (16, 18, 22), (px - 14, py - 3, 28, 7), border_radius=2)
        pygame.draw.rect(canvas, metal, (px - 14, py - 3, 28, 7), 1, border_radius=2)


def draw_tail_lights_by_style(px, py, style, stop_red, hi, trim):
    if style == "m4_g82":
        for side_s in (-1, 1):
            pts = [
                (px + side_s * 76, py - 12),
                (px + side_s * 42, py - 9),
                (px + side_s * 34, py - 4),
                (px + side_s * 76, py - 2),
            ]
            pygame.draw.polygon(canvas, (22, 24, 30), pts)
            pygame.draw.polygon(canvas, stop_red, [
                (px + side_s * 73, py - 10),
                (px + side_s * 45, py - 8),
                (px + side_s * 40, py - 5),
                (px + side_s * 73, py - 4),
            ])
        pygame.draw.line(canvas, stop_red, (px - 22, py - 8), (px + 22, py - 8), 2)
    elif style == "gtr_r34":
        for ox in (-66, -46, 46, 66):
            pygame.draw.circle(canvas, (18, 20, 26), (px + ox, py - 7), 9)
            pygame.draw.circle(canvas, stop_red, (px + ox, py - 7), 7)
            pygame.draw.circle(canvas, (255, 195, 195), (px + ox, py - 7), 2)
        sky_lbl = pygame.font.Font(None, 11).render("SKYLINE", True, (220, 226, 236))
        canvas.blit(sky_lbl, sky_lbl.get_rect(center=(px, py - 1)))
    elif style == "supra_mk4":
        for side_s in (-1, 1):
            bx = px + side_s * 54
            pygame.draw.rect(canvas, (22, 24, 30), (bx - 20, py - 11, 40, 9), border_radius=4)
            pygame.draw.circle(canvas, stop_red, (bx - 10, py - 6), 4)
            pygame.draw.circle(canvas, (245, 248, 252), (bx, py - 6), 3)
            pygame.draw.circle(canvas, (238, 178, 48), (bx + 10, py - 6), 3)
    elif style == "m8_comp":
        for side_s in (-1, 1):
            pygame.draw.polygon(canvas, (22, 24, 30), [
                (px + side_s * 76, py - 12),
                (px + side_s * 40, py - 9),
                (px + side_s * 36, py - 3),
                (px + side_s * 76, py - 2),
            ])
            pygame.draw.polygon(canvas, stop_red, [
                (px + side_s * 73, py - 10),
                (px + side_s * 43, py - 8),
                (px + side_s * 40, py - 4),
                (px + side_s * 73, py - 4),
            ])
        pygame.draw.rect(canvas, stop_red, (px - 22, py - 8, 44, 2))
    elif style == "porsche_gt3":
        pygame.draw.rect(canvas, (24, 26, 32), (px - 74, py - 12, 148, 6), border_radius=2)
        pygame.draw.line(canvas, stop_red, (px - 70, py - 9), (px + 70, py - 9), 2)
        pygame.draw.rect(canvas, (205, 32, 38), (px - 68, py + 3, 24, 4), border_radius=1)
        pygame.draw.rect(canvas, (205, 32, 38), (px + 44, py + 3, 24, 4), border_radius=1)
    elif style == "r8_v10":
        for side_s in (-1, 1):
            pygame.draw.polygon(canvas, (24, 26, 32), [
                (px + side_s * 76, py - 12),
                (px + side_s * 38, py - 10),
                (px + side_s * 42, py - 3),
                (px + side_s * 76, py - 4),
            ])
            pygame.draw.rect(canvas, stop_red, (px + side_s * 43 - 15 if side_s < 0 else px + 43, py - 9, 30, 4), border_radius=1)
        pygame.draw.rect(canvas, (24, 28, 36), (px - 56, py - 2, 112, 11), border_radius=2)
    elif style == "amg_gtr":
        for side_s in (-1, 1):
            pygame.draw.polygon(canvas, (24, 26, 32), [
                (px + side_s * 76, py - 11),
                (px + side_s * 38, py - 8),
                (px + side_s * 42, py - 2),
                (px + side_s * 76, py - 3),
            ])
            pygame.draw.line(canvas, stop_red, (px + side_s * 43, py - 6), (px + side_s * 72, py - 8), 3)
    elif style in ("mclaren_570s", "mclaren_720s"):
        for side_s in (-1, 1):
            pygame.draw.polygon(canvas, (22, 24, 30), [
                (px + side_s * 75, py - 12),
                (px + side_s * 42, py - 7),
                (px + side_s * 48, py - 2),
                (px + side_s * 75, py - 4),
            ])
            pygame.draw.line(canvas, stop_red, (px + side_s * 46, py - 6), (px + side_s * 72, py - 9), 2)
    elif style == "ferrari_f430":
        for ox in (-66, -46, 46, 66):
            pygame.draw.circle(canvas, (20, 22, 28), (px + ox, py - 7), 8)
            pygame.draw.circle(canvas, stop_red, (px + ox, py - 7), 6)
        pygame.draw.rect(canvas, (22, 24, 30), (px - 36, py - 9, 72, 4), border_radius=1)
    elif style == "huracan_evo":
        for side_s in (-1, 1):
            pygame.draw.polygon(canvas, (20, 22, 28), [
                (px + side_s * 76, py - 12),
                (px + side_s * 40, py - 8),
                (px + side_s * 54, py - 2),
                (px + side_s * 76, py - 4),
            ])
            pygame.draw.line(canvas, stop_red, (px + side_s * 44, py - 7), (px + side_s * 72, py - 9), 2)
        pygame.draw.rect(canvas, (22, 24, 30), (px - 44, py - 3, 88, 12), border_radius=2)
    elif style == "mclaren_p1":
        pygame.draw.arc(canvas, stop_red, (px - 76, py - 16, 152, 20), 0.0, math.pi, 3)
        pygame.draw.rect(canvas, (22, 24, 30), (px - 48, py - 2, 96, 12), border_radius=2)
    elif style == "valkyrie":
        pygame.draw.line(canvas, stop_red, (px - 74, py - 8), (px - 42, py - 6), 2)
        pygame.draw.line(canvas, stop_red, (px + 42, py - 6), (px + 74, py - 8), 2)
    elif style == "chiron_divo":
        pygame.draw.rect(canvas, (20, 22, 28), (px - 74, py - 12, 148, 6), border_radius=2)
        pygame.draw.line(canvas, stop_red, (px - 70, py - 9), (px + 70, py - 9), 3)
        pygame.draw.rect(canvas, (22, 24, 30), (px - 68, py - 5, 136, 15), border_radius=3)
    elif style == "f1_2022":
        pygame.draw.rect(canvas, stop_red, (px - 5, py - 4, 10, 9), border_radius=1)
    elif style == "jesko":
        for side_s in (-1, 1):
            pygame.draw.polygon(canvas, (22, 24, 30), [
                (px + side_s * 76, py - 12),
                (px + side_s * 42, py - 8),
                (px + side_s * 48, py - 3),
                (px + side_s * 76, py - 4),
            ])
            pygame.draw.line(canvas, stop_red, (px + side_s * 45, py - 7), (px + side_s * 72, py - 9), 2)
    elif style == "leon_fr":
        pygame.draw.polygon(canvas, (28, 30, 36), [(px - 74, py - 12), (px - 38, py - 9), (px - 44, py - 2), (px - 74, py - 3)])
        pygame.draw.polygon(canvas, stop_red, [(px - 71, py - 10), (px - 42, py - 8), (px - 46, py - 4), (px - 71, py - 5)])
        pygame.draw.polygon(canvas, (28, 30, 36), [(px + 74, py - 12), (px + 38, py - 9), (px + 44, py - 2), (px + 74, py - 3)])
        pygame.draw.polygon(canvas, stop_red, [(px + 71, py - 10), (px + 42, py - 8), (px + 46, py - 4), (px + 71, py - 5)])
    elif style == "golf_gti":
        pygame.draw.polygon(canvas, (30, 32, 38), [(px - 75, py - 11), (px - 36, py - 9), (px - 36, py - 3), (px - 75, py - 3)])
        pygame.draw.rect(canvas, stop_red, (px - 72, py - 9, 34, 4), border_radius=1)
        pygame.draw.polygon(canvas, (30, 32, 38), [(px + 75, py - 11), (px + 36, py - 9), (px + 36, py - 3), (px + 75, py - 3)])
        pygame.draw.rect(canvas, stop_red, (px + 38, py - 9, 34, 4), border_radius=1)
    elif style == "civic_vtec":
        for s_x in (-56, 56):
            pygame.draw.rect(canvas, stop_red, (px + s_x - 17, py - 13, 34, 11), border_radius=2)
            pygame.draw.rect(canvas, (238, 198, 64), (px + s_x - 6, py - 7, 12, 4), border_radius=1)
    elif style == "octavia_rs":
        pygame.draw.polygon(canvas, (28, 30, 36), [(px - 75, py - 11), (px - 36, py - 8), (px - 42, py - 3), (px - 75, py - 3)])
        pygame.draw.rect(canvas, stop_red, (px - 72, py - 9, 32, 4), border_radius=1)
        pygame.draw.polygon(canvas, (28, 30, 36), [(px + 75, py - 11), (px + 36, py - 8), (px + 42, py - 3), (px + 75, py - 3)])
        pygame.draw.rect(canvas, stop_red, (px + 40, py - 9, 32, 4), border_radius=1)
    elif style == "passat_tdi":
        pygame.draw.rect(canvas, (28, 30, 36), (px - 73, py - 11, 35, 8), border_radius=2)
        pygame.draw.rect(canvas, stop_red, (px - 70, py - 8, 29, 3), border_radius=1)
        pygame.draw.rect(canvas, (28, 30, 36), (px + 38, py - 11, 35, 8), border_radius=2)
        pygame.draw.rect(canvas, stop_red, (px + 41, py - 8, 29, 3), border_radius=1)
    elif style == "audi_s3":
        pygame.draw.polygon(canvas, (24, 26, 32), [(px - 75, py - 11), (px - 37, py - 9), (px - 41, py - 3), (px - 75, py - 3)])
        pygame.draw.rect(canvas, stop_red, (px - 71, py - 8, 30, 3), border_radius=1)
        pygame.draw.polygon(canvas, (24, 26, 32), [(px + 75, py - 11), (px + 37, py - 9), (px + 41, py - 3), (px + 75, py - 3)])
        pygame.draw.rect(canvas, stop_red, (px + 41, py - 8, 30, 3), border_radius=1)
    elif style == "hatch":
        pygame.draw.rect(canvas, stop_red, (px - 68, py - 12, 26, 11), border_radius=3)
        pygame.draw.rect(canvas, stop_red, (px + 42, py - 12, 26, 11), border_radius=3)
    elif style == "sedan":
        pygame.draw.rect(canvas, stop_red, (px - 70, py - 10, 32, 8), border_radius=2)
        pygame.draw.rect(canvas, stop_red, (px + 38, py - 10, 32, 8), border_radius=2)
    elif style == "coupe":
        pygame.draw.polygon(canvas, stop_red, [(px - 74, py - 13), (px - 40, py - 10), (px - 44, py - 3), (px - 74, py - 3)])
        pygame.draw.polygon(canvas, stop_red, [(px + 74, py - 13), (px + 40, py - 10), (px + 44, py - 3), (px + 74, py - 3)])
    elif style == "gtr":
        for ox in (-64, -45, 45, 64):
            pygame.draw.circle(canvas, (18, 20, 26), (px + ox, py - 6), 9)
            pygame.draw.circle(canvas, stop_red, (px + ox, py - 6), 7)
            pygame.draw.circle(canvas, (255, 185, 185), (px + ox, py - 6), 2)
    elif style == "supra":
        for side_s in (-1, 1):
            base_x = px + side_s * 54
            pygame.draw.rect(canvas, (22, 24, 30), (base_x - 18, py - 11, 36, 9), border_radius=4)
            pygame.draw.circle(canvas, stop_red, (base_x - 8, py - 6), 4)
            pygame.draw.circle(canvas, (255, 220, 120), (base_x + 1, py - 6), 3)
            pygame.draw.circle(canvas, stop_red, (base_x + 9, py - 6), 4)
    elif style == "porsche":
        pygame.draw.rect(canvas, stop_red, (px - 72, py - 11, 144, 5), border_radius=2)
        pygame.draw.line(canvas, (255, 200, 200), (px - 68, py - 9), (px + 68, py - 9), 1)
        pygame.draw.rect(canvas, (195, 32, 38), (px - 66, py + 2, 22, 4), border_radius=1)
        pygame.draw.rect(canvas, (195, 32, 38), (px + 44, py + 2, 22, 4), border_radius=1)
    elif style in ("ferrari", "super"):
        pygame.draw.circle(canvas, stop_red, (px - 56, py - 7), 8)
        pygame.draw.circle(canvas, stop_red, (px + 56, py - 7), 8)
    elif style == "lambo":
        pygame.draw.polygon(canvas, stop_red, [(px - 74, py - 12), (px - 44, py - 8), (px - 56, py - 1), (px - 74, py - 3)])
        pygame.draw.polygon(canvas, stop_red, [(px + 74, py - 12), (px + 44, py - 8), (px + 56, py - 1), (px + 74, py - 3)])
    elif style == "mclaren":
        pygame.draw.polygon(canvas, stop_red, [(px - 72, py - 11), (px - 42, py - 7), (px - 46, py - 3), (px - 72, py - 6)])
        pygame.draw.polygon(canvas, stop_red, [(px + 72, py - 11), (px + 42, py - 7), (px + 46, py - 3), (px + 72, py - 6)])
    elif style == "bugatti":
        pygame.draw.rect(canvas, stop_red, (px - 72, py - 8, 144, 5), border_radius=2)
    else:
        pygame.draw.polygon(canvas, stop_red, [(px - 74, py - 12), (px - 42, py - 9), (px - 46, py - 3), (px - 74, py - 4)])
        pygame.draw.polygon(canvas, stop_red, [(px + 74, py - 12), (px + 42, py - 9), (px + 46, py - 3), (px + 74, py - 4)])


def draw_pixel_car(cx, cy, car_idx, cfg, drift, brake, shielded=False):
    px = int(cx + drift * 28.0)
    py = int(cy)
    cs = int(drift * 8.5)
    body = cfg["body"]
    trim = cfg["trim"]
    style = cfg.get("style", "coupe")
    plate_txt = cfg.get("plate", "16 AS 2026")
    sub_txt = cfg.get("sub", "")
    hi = (min(255, body[0] + 22), min(255, body[1] + 22), min(255, body[2] + 22))
    shade = (max(0, body[0] - 24), max(0, body[1] - 24), max(0, body[2] - 24))
    stop_red = (255, 110, 110) if brake else (210, 22, 28)

    if style in ("moto_sport", "moto_tour", "diavel_v4", "s1000rr"):
        pygame.draw.rect(canvas, (16, 18, 22), (px - 10, py + 13, 20, 12), border_radius=3)
        if style == "moto_tour":
            pygame.draw.rect(canvas, body, (px - 42, py - 10, 16, 20), border_radius=4)
            pygame.draw.rect(canvas, body, (px + 26, py - 10, 16, 20), border_radius=4)
            pygame.draw.polygon(canvas, body, [(px - 28, py - 16), (px + 28, py - 16), (px + 22, py + 12), (px - 22, py + 12)])
        elif style == "diavel_v4":
            pygame.draw.rect(canvas, (14, 16, 20), (px - 12, py + 12, 24, 13), border_radius=4)
            pygame.draw.polygon(canvas, body, [(px - 22, py - 18), (px + 22, py - 18), (px + 15, py + 12), (px - 15, py + 12)])
            pygame.draw.rect(canvas, (22, 24, 30), (px - 14, py - 10, 28, 18), border_radius=3)
        elif style == "s1000rr":
            pygame.draw.rect(canvas, (14, 16, 20), (px - 11, py + 12, 22, 13), border_radius=3)
            pygame.draw.polygon(canvas, body, [(px - 24, py - 17), (px + 24, py - 17), (px + 16, py + 11), (px - 16, py + 11)])
            pygame.draw.polygon(canvas, (24, 27, 34), [(px - 14, py - 12), (px + 14, py - 12), (px + 10, py + 6), (px - 10, py + 6)])
            pygame.draw.rect(canvas, (150, 158, 170), (px + 14, py - 1, 7, 13), border_radius=2)
        else:
            pygame.draw.polygon(canvas, body, [(px - 24, py - 15), (px + 24, py - 15), (px + 17, py + 12), (px - 17, py + 12)])
        pygame.draw.circle(canvas, (26, 30, 38), (px + cs // 2, py - 35), 12)
        pygame.draw.line(canvas, trim, (px + cs // 2 - 8, py - 36), (px + cs // 2 + 8, py - 36), 2)
        pygame.draw.rect(canvas, stop_red, (px - 16, py - 7, 32, 6), border_radius=2)
        draw_car_logo(px, py - 11, cfg, trim, hi)
        draw_tr_plate(px, py + 9, plate_txt)
    elif style in ("f1", "f1_2022"):
        wide_f1 = 98 if style == "f1_2022" else 96
        pygame.draw.rect(canvas, body, (px - wide_f1, py - 47, wide_f1 * 2, 8), border_radius=2)
        pygame.draw.line(canvas, trim, (px - wide_f1 + 2, py - 47), (px + wide_f1 - 2, py - 47), 2)
        pygame.draw.rect(canvas, (30, 34, 42), (px - 6, py - 39, 12, 22))
        draw_wheels_rear(px, py, wide_f1 - 10, wh_w=26, wh_h=13)
        pygame.draw.polygon(canvas, body, [(px - 66, py - 17), (px + 66, py - 17), (px + 44, py + 16), (px - 44, py + 16)])
        pygame.draw.circle(canvas, trim, (px + cs // 2, py - 24), 11)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 12, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide_f1 - 24, style, body, trim)
    elif style in ("leon_fr", "golf_gti", "audi_s3"):
        draw_wheels_rear(px, py, 72)
        draw_cabin_and_glass(px, py, cs, body, roof_w=86, roof_h=22, glass_w=68, glass_h=12, wiper=True, fin=(style == "golf_gti"))
        pygame.draw.polygon(canvas, body, [(px - 76, py - 16), (px + 76, py - 16), (px + 73, py + 17), (px - 73, py + 17)])
        pygame.draw.line(canvas, hi, (px - 70, py - 14), (px + 70, py - 14), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 8, cfg, trim, hi)
        if sub_txt:
            sl = pygame.font.Font(None, 11).render(sub_txt, True, shade)
            canvas.blit(sl, sl.get_rect(center=(px, py - 1)))
        draw_tr_plate(px, py + 8, plate_txt)
        if style == "leon_fr":
            pygame.draw.circle(canvas, (195, 200, 210), (px - 48, py + 15), 3)
            pygame.draw.circle(canvas, (195, 200, 210), (px + 48, py + 15), 3)
        elif style == "audi_s3":
            pygame.draw.ellipse(canvas, (195, 200, 210), (px - 56, py + 13, 14, 4))
            pygame.draw.ellipse(canvas, (195, 200, 210), (px + 42, py + 13, 14, 4))
        else:
            pygame.draw.rect(canvas, (185, 190, 200), (px - 50, py + 14, 14, 3), border_radius=1)
            pygame.draw.rect(canvas, (185, 190, 200), (px + 36, py + 14, 14, 3), border_radius=1)
    elif style in ("civic_vtec", "octavia_rs", "passat_tdi"):
        draw_wheels_rear(px, py, 72)
        draw_cabin_and_glass(px, py, cs, body, roof_w=78, roof_h=20, glass_w=56, glass_h=10, wiper=False, fin=(style in ("civic_vtec", "passat_tdi")))
        pygame.draw.polygon(canvas, body, [(px - 77, py - 15), (px + 77, py - 15), (px + 73, py + 17), (px - 73, py + 17)])
        pygame.draw.line(canvas, shade, (px - 44, py - 12), (px + 44, py - 12), 2)
        pygame.draw.line(canvas, hi, (px - 72, py - 14), (px + 72, py - 14), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 9, cfg, trim, hi)
        if sub_txt:
            sl = pygame.font.Font(None, 11).render(sub_txt, True, shade)
            canvas.blit(sl, sl.get_rect(center=(px, py - 2)))
        draw_tr_plate(px, py + 8, plate_txt)
        if style == "civic_vtec":
            pygame.draw.rect(canvas, (210, 28, 34), (px - 34, py + 14, 12, 3), border_radius=1)
        elif style == "octavia_rs":
            pygame.draw.rect(canvas, (210, 28, 34), (px - 56, py + 15, 14, 2), border_radius=1)
            pygame.draw.rect(canvas, (210, 28, 34), (px + 42, py + 15, 14, 2), border_radius=1)
        else:
            pygame.draw.rect(canvas, (205, 212, 224), (px - 58, py + 14, 18, 3), border_radius=1)
            pygame.draw.rect(canvas, (205, 212, 224), (px + 40, py + 14, 18, 3), border_radius=1)
    elif style == "m4_g82":
        wide = 81
        draw_wheels_rear(px, py, wide - 4, wh_w=22, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=78, roof_h=18, glass_w=58, glass_h=10, fin=True)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 92, py - 19, trim, trim, gt_wing=False)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "gtr_r34":
        wide = 81
        draw_wheels_rear(px, py, wide - 3, wh_w=23, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=78, roof_h=19, glass_w=60, glass_h=10, wiper=True)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 4, py + 15), (px - wide + 4, py + 15)])
        draw_rear_wing(px, py, cs, 148, py - 37, body, trim, gt_wing=True)
        pygame.draw.line(canvas, hi, (px - wide + 6, py - 13), (px + wide - 6, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 13, cfg, trim, hi)
        draw_tr_plate(px, py + 6, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "supra_mk4":
        wide = 80
        draw_wheels_rear(px, py, wide - 4, wh_w=22, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=76, roof_h=18, glass_w=56, glass_h=10)
        pygame.draw.polygon(
            canvas,
            body,
            [
                (px - wide, py - 13),
                (px - 52, py - 18),
                (px + 52, py - 18),
                (px + wide, py - 13),
                (px + wide - 5, py + 15),
                (px - wide + 5, py + 15),
            ],
        )
        draw_rear_wing(px, py, cs, 114, py - 22, body, trim, gt_wing=False)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 12), (px + wide - 8, py - 12), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 13, cfg, trim, hi)
        draw_tr_plate(px, py + 5, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "m8_comp":
        wide = 82
        draw_wheels_rear(px, py, wide - 4, wh_w=23, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=78, roof_h=17, glass_w=58, glass_h=9, fin=True)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 94, py - 19, trim, trim, gt_wing=False)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "porsche_gt3":
        wide = 82
        draw_wheels_rear(px, py, wide - 4, wh_w=23, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=72, roof_h=18, glass_w=54, glass_h=10)
        pygame.draw.polygon(
            canvas,
            body,
            [
                (px - wide, py - 13),
                (px - 56, py - 19),
                (px + 56, py - 19),
                (px + wide, py - 13),
                (px + wide - 5, py + 15),
                (px - wide + 5, py + 15),
            ],
        )
        draw_rear_wing(px, py, cs, 162, py - 42, body, (22, 24, 30), gt_wing=True)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 12), (px + wide - 8, py - 12), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 3, cfg, trim, hi)
        draw_tr_plate(px, py + 6, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "r8_v10":
        wide = 84
        draw_wheels_rear(px, py, wide - 4, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=72, roof_h=15, glass_w=54, glass_h=8)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 102, py - 18, trim, trim, gt_wing=False)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 13, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "amg_gtr":
        wide = 83
        draw_wheels_rear(px, py, wide - 4, wh_w=23, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=74, roof_h=17, glass_w=56, glass_h=9)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 14), (px + wide, py - 14), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 138, py - 32, trim, trim, gt_wing=True)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 12), (px + wide - 8, py - 12), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 11, cfg, trim, hi)
        draw_tr_plate(px, py + 5, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style in ("mclaren_570s", "mclaren_720s"):
        wide = 84
        draw_wheels_rear(px, py, wide - 4, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, (28, 32, 40), roof_w=72, roof_h=15, glass_w=54, glass_h=8)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        pygame.draw.polygon(canvas, (28, 32, 40), [(px - 36, py - 15), (px + 36, py - 15), (px + 30, py - 1), (px - 30, py - 1)])
        if style == "mclaren_720s":
            draw_rear_wing(px, py, cs, 128, py - 24, (28, 32, 40), trim, gt_wing=True)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "ferrari_f430":
        wide = 82
        draw_wheels_rear(px, py, wide - 4, wh_w=23, wh_h=12)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        pygame.draw.rect(canvas, (26, 28, 34), (px - 34, py - 17, 14, 5), border_radius=4)
        pygame.draw.rect(canvas, (26, 28, 34), (px + 20, py - 17, 14, 5), border_radius=4)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "huracan_evo":
        wide = 84
        draw_wheels_rear(px, py, wide - 4, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=72, roof_h=16, glass_w=54, glass_h=8)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 96, py - 18, trim, trim, gt_wing=False)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "mclaren_p1":
        wide = 85
        draw_wheels_rear(px, py, wide - 4, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, (26, 29, 36), roof_w=72, roof_h=15, glass_w=54, glass_h=8)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 146, py - 34, (26, 29, 36), trim, gt_wing=True)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "valkyrie":
        wide = 86
        draw_wheels_rear(px, py, wide - 3, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=64, roof_h=15, glass_w=46, glass_h=8, fin=True)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 6, py + 15), (px - wide + 6, py + 15)])
        draw_rear_wing(px, py, cs, 128, py - 22, body, (220, 226, 236), gt_wing=False)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "chiron_divo":
        wide = 85
        draw_wheels_rear(px, py, wide - 4, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=74, roof_h=16, glass_w=56, glass_h=8)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 5, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "jesko":
        wide = 85
        draw_wheels_rear(px, py, wide - 4, wh_w=24, wh_h=12)
        draw_cabin_and_glass(px, py, cs, body, roof_w=72, roof_h=15, glass_w=54, glass_h=8, fin=True)
        pygame.draw.polygon(canvas, body, [(px - wide, py - 15), (px + wide, py - 15), (px + wide - 5, py + 15), (px - wide + 5, py + 15)])
        draw_rear_wing(px, py, cs, 152, py - 37, (26, 29, 36), trim, gt_wing=True)
        pygame.draw.line(canvas, hi, (px - wide + 8, py - 13), (px + wide - 8, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 12, cfg, trim, hi)
        draw_tr_plate(px, py + 4, plate_txt)
        draw_diffuser_and_exhaust(px, py, wide, style, body, trim)
    elif style == "porsche":
        draw_wheels_rear(px, py, 75)
        draw_cabin_and_glass(px, py, cs, body, roof_w=70, roof_h=18, glass_w=52, glass_h=10)
        pygame.draw.polygon(
            canvas,
            body,
            [
                (px - 83, py - 13),
                (px - 56, py - 19),
                (px + 56, py - 19),
                (px + 83, py - 13),
                (px + 77, py + 17),
                (px - 77, py + 17),
            ],
        )
        draw_rear_wing(px, py, cs, 118, py - 21, body, trim, gt_wing=False)
        pygame.draw.line(canvas, hi, (px - 68, py - 16), (px + 68, py - 16), 2)
        draw_tail_lights_by_style(px, py, "porsche", stop_red, hi, trim)
        draw_car_logo(px, py - 3, cfg, trim, hi)
        draw_tr_plate(px, py + 9, plate_txt)
        pygame.draw.ellipse(canvas, (195, 202, 214), (px - 56, py + 14, 16, 4))
        pygame.draw.ellipse(canvas, (195, 202, 214), (px + 40, py + 14, 16, 4))
    elif style == "gtr":
        draw_wheels_rear(px, py, 77)
        draw_cabin_and_glass(px, py, cs, body, roof_w=76, roof_h=17, glass_w=56, glass_h=9)
        pygame.draw.polygon(
            canvas,
            body,
            [
                (px - 84, py - 15),
                (px + 84, py - 15),
                (px + 79, py + 17),
                (px - 79, py + 17),
            ],
        )
        draw_rear_wing(px, py, cs, 144, py - 38, body, trim, gt_wing=True)
        draw_tail_lights_by_style(px, py, "gtr", stop_red, hi, trim)
        draw_car_logo(px, py - 10, cfg, trim, hi)
        draw_tr_plate(px, py + 6, plate_txt)
        for ex_x in (-58, -42, 42, 58):
            pygame.draw.circle(canvas, (195, 202, 214), (px + ex_x, py + 15), 3)
    elif style == "supra":
        draw_wheels_rear(px, py, 74)
        draw_cabin_and_glass(px, py, cs, body, roof_w=72, roof_h=17, glass_w=52, glass_h=9)
        pygame.draw.polygon(
            canvas,
            body,
            [
                (px - 82, py - 13),
                (px - 48, py - 18),
                (px + 48, py - 18),
                (px + 82, py - 13),
                (px + 76, py + 17),
                (px - 76, py + 17),
            ],
        )
        draw_rear_wing(px, py, cs, 134, py - 35, body, trim, gt_wing=True)
        draw_tail_lights_by_style(px, py, "supra", stop_red, hi, trim)
        draw_car_logo(px, py - 10, cfg, trim, hi)
        draw_tr_plate(px, py + 6, plate_txt)
        pygame.draw.ellipse(canvas, (195, 202, 214), (px - 54, py + 14, 15, 4))
        pygame.draw.ellipse(canvas, (195, 202, 214), (px + 39, py + 14, 15, 4))
    elif style in ("ferrari", "lambo", "mclaren", "super", "bugatti", "hyper", "coupe"):
        wide = 84 if style in ("ferrari", "lambo", "bugatti", "hyper") else 78
        r_w = 70 if style in ("ferrari", "lambo", "mclaren", "super", "bugatti", "hyper") else 76
        r_h = 14 if style in ("ferrari", "lambo", "mclaren", "super", "bugatti", "hyper") else 17
        draw_wheels_rear(px, py, wide - 5)
        draw_cabin_and_glass(px, py, cs, body, roof_w=r_w, roof_h=r_h, glass_w=r_w - 18, glass_h=8)
        pygame.draw.polygon(
            canvas,
            body,
            [
                (px - wide, py - 15),
                (px + wide, py - 15),
                (px + wide - 5, py + 17),
                (px - wide + 5, py + 17),
            ],
        )
        pygame.draw.line(canvas, hi, (px - wide + 6, py - 13), (px + wide - 6, py - 13), 2)
        draw_tail_lights_by_style(px, py, style, stop_red, hi, trim)
        draw_car_logo(px, py - 4, cfg, trim, hi)
        draw_tr_plate(px, py + 7, plate_txt)
        if style == "lambo":
            pygame.draw.rect(canvas, (190, 196, 208), (px - 18, py + 14, 13, 3), border_radius=1)
            pygame.draw.rect(canvas, (190, 196, 208), (px + 5, py + 14, 13, 3), border_radius=1)
        else:
            ex_w = 14 if style in ("ferrari", "hyper", "coupe") else 10
            pygame.draw.rect(canvas, (190, 196, 208), (px - 54, py + 14, ex_w, 3), border_radius=1)
            pygame.draw.rect(canvas, (190, 196, 208), (px + 54 - ex_w, py + 14, ex_w, 3), border_radius=1)

    if shielded:
        pygame.draw.ellipse(canvas, (95, 225, 255), (px - 98, py - 50, 196, 86), 2)


def rot_pt(cx, cy, dx, dy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def draw_steering_wheel(cx, cy, cfg, steer_input, drift, scale=1.0):
    wtype = cfg.get("wheel", "sport")
    trim = cfg["trim"]
    body = cfg["body"]
    eff_steer = steer_input if abs(steer_input) > 0.02 else clamp(drift * 0.85, -1.0, 1.0)
    ang = clamp(eff_steer * 0.72, -0.78, 0.78)
    sc = scale

    if wtype == "moto":
        lx, ly = rot_pt(cx, cy, -90 * sc, -11 * sc, ang * 0.65)
        rx_p, ry_p = rot_pt(cx, cy, 90 * sc, -11 * sc, ang * 0.65)
        mx, my = rot_pt(cx, cy, 0.0, 10 * sc, ang * 0.65)
        pygame.draw.line(canvas, (30, 34, 42), (lx, ly), (mx, my), max(4, int(7 * sc)))
        pygame.draw.line(canvas, (30, 34, 42), (mx, my), (rx_p, ry_p), max(4, int(7 * sc)))
        pygame.draw.circle(canvas, trim, (int(lx), int(ly)), max(4, int(6 * sc)))
        pygame.draw.circle(canvas, trim, (int(rx_p), int(ry_p)), max(4, int(6 * sc)))
        return

    rad_x = 58 * sc
    rad_y = 54 * sc
    steps = 12
    ring = []
    for i in range(steps):
        th = (2.0 * math.pi * i) / steps
        ring.append(rot_pt(cx, cy, math.cos(th) * rad_x, math.sin(th) * rad_y, ang))
    pygame.draw.polygon(canvas, (20, 23, 30), ring)
    pygame.draw.polygon(canvas, trim, ring, max(2, int(3 * sc)))
    p_hub = rot_pt(cx, cy, 0.0, 1 * sc, ang)
    pygame.draw.circle(canvas, (28, 32, 42), (int(p_hub[0]), int(p_hub[1])), max(6, int(14 * sc)))
    pygame.draw.circle(canvas, body, (int(p_hub[0]), int(p_hub[1])), max(3, int(6 * sc)))


def draw_cockpit_overlay(car_idx, cfg, steer_input, drift, kmh, top_kmh, gear):
    ctype = cfg.get("cockpit", "hatch_sedan")
    if ctype != "moto":
        pygame.draw.polygon(canvas, (18, 21, 28), [(0, 0), (VW, 0), (VW - 102, 34), (102, 34)])
        pygame.draw.polygon(canvas, (18, 21, 28), [(0, VH), (0, 150), (123, 34), (145, 34), (23, VH)])
        pygame.draw.polygon(canvas, (18, 21, 28), [(VW, VH), (VW, 150), (VW - 123, 34), (VW - 145, 34), (VW - 23, VH)])
    dash_top = 318
    pygame.draw.polygon(canvas, (22, 26, 35), [(0, VH - 135), (160, dash_top + 22), (VW - 160, dash_top + 22), (VW, VH - 135), (VW, VH), (0, VH)])
    draw_kmh_gauge(kmh, top_kmh, gear, anchor_x=VW // 2 - 66, anchor_y=dash_top + 40, compact=True)
    draw_steering_wheel(VW // 2 - 66, VH - 86, cfg, steer_input, drift, scale=1.05)


def draw_hood_overlay(cfg):
    body = cfg["body"]
    hi = (min(255, body[0] + 34), min(255, body[1] + 34), min(255, body[2] + 34))
    pygame.draw.polygon(canvas, body, [(174, VH), (336, VH - 73), (VW - 336, VH - 73), (VW - 174, VH)])
    pygame.draw.line(canvas, hi, (336, VH - 73), (VW - 336, VH - 73), 2)


def draw_traffic_sprite(cx, cy, scale, body, is_opp, lat_offset=0.0, vtype="sedan", body_len=200.0):
    sc = clamp(scale, 0.20, 2.2)
    px, py = int(cx), int(cy)
    bw = max(12, int(92 * sc))
    bh = max(8, int(26 * sc))
    rw = max(8, int(58 * sc))
    rh = max(5, int(14 * sc))
    wh_w = max(4, int(16 * sc))
    wh_h = max(4, int(16 * sc))

    pygame.draw.ellipse(canvas, (14, 16, 22), (px - bw // 2 - 3, py + bh // 2 - 1, bw + 6, max(4, int(8 * sc))))
    wy = py + max(1, int(4 * sc))
    pygame.draw.rect(canvas, (16, 18, 22), (px - bw // 2 - wh_w // 4, wy, wh_w, wh_h), border_radius=2)
    pygame.draw.rect(canvas, (16, 18, 22), (px + bw // 2 - (3 * wh_w) // 4, wy, wh_w, wh_h), border_radius=2)

    pygame.draw.polygon(
        canvas,
        body,
        [
            (px - rw // 2 - 4, py - bh // 2 + 1),
            (px - rw // 2 + 5, py - bh // 2 - rh),
            (px + rw // 2 - 5, py - bh // 2 - rh),
            (px + rw // 2 + 4, py - bh // 2 + 1),
        ],
    )
    pygame.draw.rect(canvas, body, (px - bw // 2, py - bh // 2, bw, bh), border_radius=max(2, int(4 * sc)))
    lw = max(4, int(18 * sc))
    lh = max(2, int(6 * sc))
    light_col = (255, 248, 195) if is_opp else (225, 35, 35)
    pygame.draw.rect(canvas, light_col, (px - bw // 2 + 4, py - lh // 2, lw, lh), border_radius=1)
    pygame.draw.rect(canvas, light_col, (px + bw // 2 - lw - 4, py - lh // 2, lw, lh), border_radius=1)


def draw_barrier(sx1, sy1, sw1, sx2, sy2, sw2, seg_idx, is_left):
    if sy2 >= sy1 - 0.5 or sy1 <= HOR_Y + 0.25 or sw1 < 3.0:
        return
    sy2_clamped = max(float(HOR_Y), sy2)
    t_clip = clamp((sy1 - sy2_clamped) / max(1e-5, sy1 - sy2), 0.0, 1.0)
    sx2_c = sx1 + (sx2 - sx1) * t_clip
    sw2_c = max(1.0, sw1 + (sw2 - sw1) * t_clip)

    side = -1.0 if is_left else 1.0
    b1i, b1o = int(sx1 + side * sw1 * 1.14), int(sx1 + side * sw1 * 1.30)
    b2i, b2o = int(sx2_c + side * sw2_c * 1.14), int(sx2_c + side * sw2_c * 1.30)
    bh1 = clamp(sw1 * 0.13, 2.0, 44.0)
    bh2 = clamp(sw2_c * 0.13, 1.5, 34.0)
    y1, y2 = int(sy1), int(sy2_clamped)
    if y2 >= y1 or abs(b1i - b2i) > 420:
        return

    stripe_col = (215, 48, 48) if (seg_idx % 2 == 0) else (240, 242, 246)
    pygame.draw.polygon(canvas, stripe_col, [(b1i, int(y1 - bh1)), (b1i, y1), (b2i, y2), (b2i, int(y2 - bh2))])
    pygame.draw.polygon(canvas, (220, 224, 232), [(b1i, int(y1 - bh1)), (b1o, int(y1 - bh1)), (b2o, int(y2 - bh2)), (b2i, int(y2 - bh2))])


def draw_road_and_traffic(mcfg, segs, lap_pos, rx, road_off, span_len, traffic, cam_mode="ARKA"):
    is_hw = mcfg["kind"] == "highway"
    canvas.fill(mcfg["sky"], (0, 0, VW, HOR_Y))
    canvas.fill(mcfg["grass"], (0, HOR_Y, VW, VH - HOR_Y))
    n_segs = len(segs)
    vis_pos = (lap_pos * VISUAL_SCROLL_SCALE) % max(1.0, span_len)
    seg_span = span_len / float(max(1, n_segs))
    start_i = int(vis_pos // seg_span)
    pct = (vis_pos % seg_span) / seg_span
    cam_x = rx * ROAD_W
    cam_h_eff = CAM_H * (0.68 if cam_mode == "KAPUT ON" else (0.76 if cam_mode == "ICERDEN" else 1.0))
    rows, x_acc, dx_c = [], 0.0, -(segs[start_i % n_segs][0] * pct)
    seg_geom = {}
    for n in range(DRAW_N):
        seg_idx = (start_i + n) % n_segs
        curve, alt = segs[seg_idx]
        z1, z2 = max(1.0, (n - pct) * SEG_LEN), max(1.0, (n + 1 - pct) * SEG_LEN)
        x1, x2 = x_acc, x_acc + dx_c
        x_acc, dx_c = x2, dx_c + curve * 2.2
        sc1, sc2 = CAM_DEPTH / z1, CAM_DEPTH / z2
        sx1, sy1, sw1 = (
            VW * 0.5 + sc1 * (x1 - cam_x + road_off) * VW * 0.5,
            VH * 0.5 + sc1 * cam_h_eff * VH * 0.5,
            sc1 * ROAD_W * VW * 0.5,
        )
        sx2, sy2, sw2 = (
            VW * 0.5 + sc2 * (x2 - cam_x + road_off) * VW * 0.5,
            VH * 0.5 + sc2 * cam_h_eff * VH * 0.5,
            sc2 * ROAD_W * VW * 0.5,
        )
        rows.append((seg_idx, alt, sx1, sy1, sw1, sx2, sy2, sw2))
        seg_geom[n] = (sx1, sy1, sw1, z1)

    traf_draws = []
    if is_hw and traffic:
        for tv in traffic:
            rel = (tv["pos"] - lap_pos) % span_len
            if rel > span_len * 0.5:
                rel -= span_len
            dist_n = rel / seg_span
            if 0.5 <= dist_n < (DRAW_N - 1):
                idx_n = int(dist_n)
                frac = dist_n - idx_n
                g1, g2 = seg_geom.get(idx_n), seg_geom.get(idx_n + 1)
                if g1 and g2:
                    sx = g1[0] + (g2[0] - g1[0]) * frac
                    sy = g1[1] + (g2[1] - g1[1]) * frac
                    sw = g1[2] + (g2[2] - g1[2]) * frac
                    z_dist = max(240.0, g1[3] + (g2[3] - g1[3]) * frac)
                    persp_scale = (CAM_DEPTH / z_dist) * 1180.0
                    lat_off = tv["rx"] - rx
                    traf_draws.append((
                        sy,
                        sx + tv["rx"] * sw,
                        sy,
                        persp_scale,
                        tv["body"],
                        tv["is_opp"],
                        lat_off,
                        tv.get("vtype", "sedan"),
                        tv.get("body_len", 200.0),
                    ))

    for seg_idx, alt, sx1, sy1, sw1, sx2, sy2, sw2 in reversed(rows):
        if sy2 >= sy1 or sy2 >= VH or sy1 <= HOR_Y:
            continue
        rm = (210, 45, 45) if alt else (240, 242, 246)
        pygame.draw.polygon(canvas, rm, [(sx2 - sw2 * 1.12, sy2), (sx2 + sw2 * 1.12, sy2), (sx1 + sw1 * 1.12, sy1), (sx1 - sw1 * 1.12, sy1)])
        pygame.draw.polygon(canvas, mcfg["road"], [(sx2 - sw2, sy2), (sx2 + sw2, sy2), (sx1 + sw1, sy1), (sx1 - sw1, sy1)])
        if is_hw:
            if alt:
                for lx_f in (-0.44, 0.0, 0.44):
                    lw1, lw2 = max(1.5, sw1 * 0.015), max(1.5, sw2 * 0.015)
                    pygame.draw.polygon(
                        canvas,
                        (236, 240, 246),
                        [
                            (sx2 + sw2 * lx_f - lw2, sy2),
                            (sx2 + sw2 * lx_f + lw2, sy2),
                            (sx1 + sw1 * lx_f + lw1, sy1),
                            (sx1 + sw1 * lx_f - lw1, sy1),
                        ],
                    )
        elif alt:
            lw1, lw2 = max(2.0, sw1 * 0.03), max(2.0, sw2 * 0.03)
            pygame.draw.polygon(canvas, (240, 210, 75), [(sx2 - lw2, sy2), (sx2 + lw2, sy2), (sx1 + lw1, sy1), (sx1 - lw1, sy1)])
        draw_barrier(sx1, sy1, sw1, sx2, sy2, sw2, seg_idx, True)
        draw_barrier(sx1, sy1, sw1, sx2, sy2, sw2, seg_idx + 1, False)

    for _, tx, ty, t_sc, t_col, t_opp, t_lat, t_vtype, t_blen in sorted(traf_draws, key=lambda item: item[0]):
        if HOR_Y < ty < VH - 40:
            draw_traffic_sprite(tx, ty, t_sc, t_col, t_opp, t_lat, t_vtype, t_blen)


def main():
    rng = random.Random(2026)
    saved_money, saved_unlocked = load_progress()
    dev_mode = False
    money = saved_money
    unlocked_cars = list(saved_unlocked)
    dev_code_input = ""
    dev_status_msg = ""

    state, car_idx, map_idx, target_laps, car_page = "MENU", 0, 4, 1, 0
    traffic_density = "ORTA"
    cam_mode_idx = 0
    segs = build_track(MAPS[map_idx])
    minimap_rect = pygame.Rect(VW - 164, 14, 150, 116)
    hud_panel_rect = pygame.Rect(VW - 198, 14, 184, 122)
    minimap_pts = build_minimap_points(segs, minimap_rect)
    traffic = create_highway_traffic(get_track_world_len(MAPS[map_idx]), rng, traffic_density)

    lap_pos = rx = road_off = kmh = drift = turbo = lap_time = weave_s = shield_timer = 0.0
    last_lap_banner = drift_acc = motor_timer = top_kmh = dist_m = money_acc = page_cool = cam_cool = 0.0
    prev_gear, cur_lap, pts, near_cnt, last_lap_sec, lap_times, pointers = 1, 1, 0, 0, None, [], {}

    btn_play = pygame.Rect(VW // 2 - 132, VH // 2 - 10, 264, 70)
    btn_dev_mode = pygame.Rect(VW - 236, VH - 68, 212, 48)
    dev_box_rect = pygame.Rect(VW // 2 - 220, VH // 2 - 36, 440, 56)
    btn_dev_confirm = pygame.Rect(VW // 2 - 186, VH // 2 + 46, 176, 52)
    btn_dev_cancel = pygame.Rect(VW // 2 + 10, VH // 2 + 46, 176, 52)

    btn_car_prev = pygame.Rect(30, 108, 52, 46)
    btn_car_next = pygame.Rect(VW - 82, 108, 52, 46)
    car_slots = [
        pygame.Rect(102 + (s % 3) * 254, 74 + (s // 3) * 64, 242, 56)
        for s in range(CAR_PAGE_SIZE)
    ]
    map_cols = 3
    map_buttons = [
        (i, pygame.Rect(78 + (i % map_cols) * 280, 274 + (i // map_cols) * 40, 264, 34))
        for i in range(len(MAPS))
    ]
    lap_buttons = [(LAP_CHOICES[i], pygame.Rect(162 + i * 164, 392, 140, 38)) for i in range(4)]
    density_buttons = [(TRAFFIC_DENSITY_CHOICES[i], pygame.Rect(198 + i * 198, 392, 168, 38)) for i in range(3)]
    btn_m_back, btn_m_go = pygame.Rect(28, VH - 78, 154, 54), pygame.Rect(VW - 182, VH - 78, 154, 54)
    btn_fin_menu, btn_pause = pygame.Rect(VW // 2 - 144, VH - 86, 288, 58), pygame.Rect(VW // 2 - 74, 14, 68, 52)
    btn_pause_resume = pygame.Rect(VW // 2 - 144, VH // 2 - 14, 288, 54)
    btn_pause_menu = pygame.Rect(VW // 2 - 144, VH // 2 + 56, 288, 54)
    btn_cam = pygame.Rect(VW // 2 + 6, 14, 90, 52)
    btn_over_retry = pygame.Rect(VW // 2 - 306, VH - 86, 284, 58)
    btn_over_menu = pygame.Rect(VW // 2 + 22, VH - 86, 284, 58)
    btn_left, btn_right = pygame.Rect(24, VH - 120, 92, 96), pygame.Rect(126, VH - 120, 92, 96)
    btn_brake, btn_gas = pygame.Rect(VW - 212, VH - 120, 92, 96), pygame.Rect(VW - 112, VH - 120, 92, 96)

    def enter_dev_code_screen():
        nonlocal dev_code_input, dev_status_msg, state
        dev_code_input = ""
        dev_status_msg = ""
        pointers.clear()
        state = "DEV_CODE"
        set_text_input_active(True, dev_box_rect)

    def exit_dev_code_screen(target_state="MENU"):
        nonlocal dev_code_input, dev_status_msg, state
        set_text_input_active(False)
        dev_code_input = ""
        dev_status_msg = ""
        state = target_state

    def earn_money(amount_float):
        nonlocal money, money_acc
        money_acc += max(0.0, amount_float)
        if money_acc >= 1.0:
            whole = int(money_acc)
            money += whole
            money_acc -= whole

    def submit_dev_code():
        nonlocal dev_mode, money, unlocked_cars, saved_money, saved_unlocked, car_idx, dev_code_input, dev_status_msg
        raw_code = dev_code_input.strip()
        norm_code = raw_code.lower()
        if raw_code == DEV_UNLOCK_CODE:
            if not dev_mode:
                saved_money = money
                saved_unlocked = list(unlocked_cars)
            dev_mode = True
            unlocked_cars = [True] * len(CARS)
            exit_dev_code_screen("MENU")
            play_sfx(buy_sfx, 0.9)
        elif dev_mode and norm_code in (DEV_EXIT_CODE, "cikis"):
            dev_mode = False
            money = saved_money
            unlocked_cars = [True] + [bool(x) for x in saved_unlocked[1:]]
            if not unlocked_cars[car_idx]:
                car_idx = 0
            exit_dev_code_screen("MENU")
            play_sfx(shift_sfx, 0.85)
        else:
            dev_status_msg = "GECERSIZ KOD!"
            set_text_input_active(True, dev_box_rect)

    def start_run():
        nonlocal segs, minimap_pts, traffic, lap_pos, rx, road_off, kmh, drift, turbo, lap_time
        nonlocal weave_s, shield_timer, last_lap_banner, drift_acc, motor_timer
        nonlocal top_kmh, dist_m, money_acc, prev_gear, cur_lap, pts, near_cnt, last_lap_sec, lap_times
        segs = build_track(MAPS[map_idx])
        minimap_pts = build_minimap_points(segs, minimap_rect)
        span_init = get_track_world_len(MAPS[map_idx])
        traffic = create_highway_traffic(span_init, rng, traffic_density)
        lap_pos = rx = road_off = kmh = drift = turbo = lap_time = weave_s = 0.0
        shield_timer = SPAWN_SHIELD_SEC if MAPS[map_idx]["kind"] == "highway" else 0.0
        last_lap_banner = drift_acc = motor_timer = top_kmh = dist_m = money_acc = 0.0
        prev_gear, cur_lap, pts, near_cnt, last_lap_sec, lap_times = 1, 1, 0, 0, None, []
        pointers.clear()

    while True:
        dt = min(0.05, clock.tick(60) / 1000.0)
        if page_cool > 0.0:
            page_cool = max(0.0, page_cool - dt)
        if cam_cool > 0.0:
            cam_cool = max(0.0, cam_cool - dt)
        taps = []
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                set_text_input_active(False)
                if not dev_mode:
                    save_progress(money, unlocked_cars)
                pygame.quit()
                sys.exit()
            elif ev.type == pygame.TEXTINPUT and state == "DEV_CODE":
                if ev.text and len(dev_code_input) + len(ev.text) <= 32:
                    dev_code_input += ev.text
                    dev_status_msg = ""
            elif ev.type == pygame.KEYDOWN:
                if state == "DEV_CODE":
                    if ev.key == pygame.K_ESCAPE:
                        exit_dev_code_screen("MENU")
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        submit_dev_code()
                    elif ev.key == pygame.K_BACKSPACE:
                        dev_code_input = dev_code_input[:-1]
                        dev_status_msg = ""
                    elif not hasattr(pygame, "TEXTINPUT") and ev.unicode and ev.unicode.isprintable() and len(dev_code_input) < 32:
                        dev_code_input += ev.unicode
                        dev_status_msg = ""
                else:
                    if ev.key == pygame.K_c and state == "RACE" and cam_cool <= 0.0:
                        cam_mode_idx = (cam_mode_idx + 1) % len(CAMERA_MODES)
                        cam_cool = 0.16
                    elif ev.key == pygame.K_ESCAPE:
                        if state == "RACE":
                            pointers.clear()
                            state = "PAUSE"
                        elif state == "PAUSE":
                            pointers.clear()
                            state = "RACE"
            elif ev.type == pygame.FINGERDOWN:
                pt = (ev.x * VW, ev.y * VH)
                pointers[("f", ev.finger_id)] = pt
                taps.append(pt)
            elif ev.type == pygame.FINGERMOTION and ("f", ev.finger_id) in pointers:
                pointers[("f", ev.finger_id)] = (ev.x * VW, ev.y * VH)
            elif ev.type == pygame.FINGERUP:
                pointers.pop(("f", ev.finger_id), None)
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                pt = to_virtual(ev.pos[0], ev.pos[1])
                pointers[("m", 0)] = pt
                taps.append(pt)
            elif ev.type == pygame.MOUSEMOTION and ("m", 0) in pointers:
                pointers[("m", 0)] = to_virtual(ev.pos[0], ev.pos[1])
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                pointers.pop(("m", 0), None)

        max_page = max(0, (len(CARS) - 1) // CAR_PAGE_SIZE)
        for pt in taps:
            if state == "MENU":
                if btn_play.collidepoint(pt):
                    state = "SETUP"
                    page_cool = 0.20
                elif btn_dev_mode.collidepoint(pt):
                    enter_dev_code_screen()
            elif state == "DEV_CODE":
                if btn_dev_confirm.collidepoint(pt):
                    submit_dev_code()
                elif btn_dev_cancel.collidepoint(pt):
                    exit_dev_code_screen("MENU")
                elif dev_box_rect.collidepoint(pt):
                    set_text_input_active(True, dev_box_rect)
            elif state == "SETUP":
                prev_hit = btn_car_prev.collidepoint(pt)
                next_hit = btn_car_next.collidepoint(pt)
                if prev_hit != next_hit and page_cool <= 0.0:
                    if prev_hit:
                        car_page = (car_page - 1) % (max_page + 1)
                    else:
                        car_page = (car_page + 1) % (max_page + 1)
                    page_cool = 0.18
                else:
                    base_i = car_page * CAR_PAGE_SIZE
                    for s_i, rect in enumerate(car_slots):
                        c_i = base_i + s_i
                        if c_i < len(CARS) and rect.collidepoint(pt):
                            if unlocked_cars[c_i] or dev_mode:
                                car_idx = c_i
                            else:
                                price = CARS[c_i]["price"]
                                if money >= price:
                                    money -= price
                                    unlocked_cars[c_i] = True
                                    car_idx = c_i
                                    money_acc = 0.0
                                    save_progress(money, unlocked_cars)
                                    play_sfx(buy_sfx, 0.9)
                for idx, rect in map_buttons:
                    if rect.collidepoint(pt):
                        map_idx = idx
                if MAPS[map_idx]["kind"] == "highway":
                    for d_choice, rect in density_buttons:
                        if rect.collidepoint(pt):
                            traffic_density = d_choice
                else:
                    for l_cnt, rect in lap_buttons:
                        if rect.collidepoint(pt):
                            target_laps = l_cnt
                if btn_m_back.collidepoint(pt):
                    state = "MENU"
                elif btn_m_go.collidepoint(pt):
                    if not (unlocked_cars[car_idx] or dev_mode):
                        car_idx = 0
                    start_run()
                    state = "RACE"
            elif state == "RACE" and btn_pause.collidepoint(pt):
                pointers.clear()
                state = "PAUSE"
            elif state == "PAUSE":
                if btn_pause_resume.collidepoint(pt):
                    pointers.clear()
                    state = "RACE"
                elif btn_pause_menu.collidepoint(pt):
                    if not dev_mode:
                        save_progress(money, unlocked_cars)
                    pointers.clear()
                    page_cool = 0.20
                    state = "SETUP"
            elif state == "RACE" and btn_cam.collidepoint(pt) and cam_cool <= 0.0:
                cam_mode_idx = (cam_mode_idx + 1) % len(CAMERA_MODES)
                cam_cool = 0.16
            elif state == "GAMEOVER":
                if btn_over_retry.collidepoint(pt):
                    start_run()
                    state = "RACE"
                elif btn_over_menu.collidepoint(pt):
                    pointers.clear()
                    state = "MENU"
            elif state == "FINISH" and btn_fin_menu.collidepoint(pt):
                pointers.clear()
                state = "MENU"

        canvas.fill((22, 26, 36))
        if state == "MENU":
            t = font_lg.render("PIXEL DRIFT", True, (255, 210, 65))
            canvas.blit(t, t.get_rect(center=(VW // 2, VH // 3)))
            if dev_mode:
                dl = font_xs.render("GELISTIRICI MODU AKTIF - TUM ARACLAR ACIK", True, (115, 245, 150))
                canvas.blit(dl, dl.get_rect(center=(VW // 2, VH // 3 + 46)))
            draw_button(btn_play, "OYNA", font_md, (40, 150, 75))
            draw_button(btn_dev_mode, "DEV MOD: ACIK" if dev_mode else "GELISTIRICI MODU", font_badge, (185, 118, 28) if dev_mode else (52, 62, 82))
        elif state == "DEV_CODE":
            dh = font_md.render("GELISTIRICI MODU", True, (255, 210, 65))
            canvas.blit(dh, dh.get_rect(center=(VW // 2, 112)))
            sub_info = "Normal moda donmek icin cikis kodunu girin" if dev_mode else "Tum araclari acmak icin kodu girin"
            di = font_xs.render(sub_info, True, (220, 228, 242))
            canvas.blit(di, di.get_rect(center=(VW // 2, 154)))

            pygame.draw.rect(canvas, (15, 18, 26), dev_box_rect, border_radius=8)
            pygame.draw.rect(canvas, (255, 210, 65), dev_box_rect, 2, border_radius=8)
            shown_txt = dev_code_input if dev_code_input else "KOD YAZIN..."
            txt_col = (255, 255, 255) if dev_code_input else (120, 130, 148)
            val_lbl = font_sm.render(shown_txt, True, txt_col)
            canvas.blit(val_lbl, val_lbl.get_rect(center=dev_box_rect.center))

            if dev_status_msg:
                err_lbl = font_badge.render(dev_status_msg, True, (255, 110, 110))
                canvas.blit(err_lbl, err_lbl.get_rect(center=(VW // 2, VH // 2 + 28)))

            draw_button(btn_dev_confirm, "ONAYLA", font_sm, (40, 150, 75))
            draw_button(btn_dev_cancel, "GERI", font_sm, (145, 45, 45))
        elif state == "SETUP":
            h = font_md.render("ARABA, MAP VE TUR SEC", True, (255, 210, 65))
            canvas.blit(h, h.get_rect(center=(VW // 2, 26)))
            mode_tag = " | DEV MOD" if dev_mode else ""
            ch = font_xs.render(f"GARAJ ({len(CARS)}) | PARA: ${money} | SAYFA {car_page + 1}/{max_page + 1}{mode_tag}", True, (115, 245, 150))
            canvas.blit(ch, ch.get_rect(center=(VW // 2, 54)))
            draw_button(btn_car_prev, "<", font_sm, (52, 60, 78))
            draw_button(btn_car_next, ">", font_sm, (52, 60, 78))

            base_i = car_page * CAR_PAGE_SIZE
            for s_i, rect in enumerate(car_slots):
                c_i = base_i + s_i
                if c_i < len(CARS):
                    is_u = unlocked_cars[c_i] or dev_mode
                    draw_car_choice_card(rect, CARS[c_i], car_idx == c_i, is_u, money >= CARS[c_i]["price"])

            mh = font_xs.render("MAP:", True, (235, 240, 250))
            canvas.blit(mh, mh.get_rect(center=(VW // 2, 258)))
            for idx, rect in map_buttons:
                draw_text_choice(rect, MAPS[idx]["name"], font_xs, map_idx == idx)
            if MAPS[map_idx]["kind"] == "highway":
                c_inf = CARS[car_idx]
                lh = font_xs.render(
                    f"4 SERIT OTOBAN (5s KORUMA) | {c_inf['name']} TOP: {int(c_inf['top_kmh'] * 1.12)} | TRAFIK:",
                    True,
                    (130, 240, 175),
                )
                canvas.blit(lh, lh.get_rect(center=(VW // 2, 372)))
                for d_choice, rect in density_buttons:
                    draw_text_choice(rect, d_choice, font_xs, traffic_density == d_choice)
            else:
                m_dist = int(MAPS[map_idx].get("real_m", 2000.0))
                lh = font_xs.render(f"PIST: {m_dist}m | TUR:", True, (235, 240, 250))
                canvas.blit(lh, lh.get_rect(center=(VW // 2, 372)))
                for l_cnt, rect in lap_buttons:
                    draw_text_choice(rect, f"{l_cnt} TUR", font_xs, target_laps == l_cnt)
            draw_button(btn_m_back, "GERI", font_sm, (145, 45, 45))
            draw_button(btn_m_go, "BASLA", font_sm, (40, 150, 75))
        elif state == "RACE":
            keys = pygame.key.get_pressed()
            gas = bool(keys[pygame.K_w] or keys[pygame.K_UP])
            brake = bool(keys[pygame.K_s] or keys[pygame.K_DOWN])
            steer = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
            for pt in pointers.values():
                if btn_gas.collidepoint(pt):
                    gas = True
                if btn_brake.collidepoint(pt):
                    brake = True
                if btn_left.collidepoint(pt):
                    steer = -1.0
                if btn_right.collidepoint(pt):
                    steer = 1.0

            cfg = CARS[car_idx]
            is_hw = MAPS[map_idx]["kind"] == "highway"
            car_top_kmh = cfg["top_kmh"] * (1.12 if is_hw else 1.0)
            t_0_100 = max(1.1, cfg["t_0_100"])
            is_moto = cfg.get("kind") == "moto"
            lap_len = get_track_world_len(MAPS[map_idx])
            lap_time += dt
            if is_hw and shield_timer > 0.0:
                shield_timer = max(0.0, shield_timer - dt)
            else:
                shield_timer = 0.0
            if last_lap_banner > 0.0:
                last_lap_banner = max(0.0, last_lap_banner - dt)

            ratio = clamp(kmh / max(1.0, car_top_kmh), 0.0, 1.0)
            gear = min(6, max(1, int(ratio * 5.99) + 1))

            base_0_100_acc = 100.0 / t_0_100
            if gas:
                aero_factor = max(0.62, 1.0 - 0.28 * (ratio ** 1.25))
                acc_kmh_s = base_0_100_acc * (1.85 - 0.12 * ratio) * aero_factor
                kmh = clamp(kmh + acc_kmh_s * dt, 0.0, car_top_kmh)
                turbo = clamp(turbo + 1.1 * dt, 0.0, 1.0)
            else:
                turbo = clamp(turbo - 1.8 * dt, 0.0, 1.0)
                if brake:
                    dec_kmh_s = 88.0
                else:
                    dec_kmh_s = 5.0 + 10.0 * (ratio ** 1.5)
                kmh = clamp(kmh - dec_kmh_s * dt, 0.0, car_top_kmh)

            if kmh < 0.25 and not gas:
                kmh = 0.0

            ratio = clamp(kmh / max(1.0, car_top_kmh), 0.0, 1.0)
            if kmh > top_kmh:
                top_kmh = kmh
            gear = min(6, max(1, int(ratio * 5.99) + 1))
            if gear != prev_gear and kmh > 25.0:
                play_sfx(shift_sfx, 0.78)
            prev_gear = gear

            motor_timer -= dt
            if motor_timer <= 0.0 and (gas or kmh > 8.0):
                rpm_load = (0.35 if gas else 0.08) + ratio * (0.65 if gas else 0.35)
                if is_moto:
                    motor_timer = max(0.095, 0.175 - ratio * 0.065)
                    snd_choice = engine_high_sfx if ratio > 0.52 else (engine_mid_sfx if (gas or kmh > 35.0) else engine_low_sfx)
                    play_sfx(snd_choice, clamp(0.16 + rpm_load * 0.34, 0.14, 0.52))
                else:
                    motor_timer = max(0.115, 0.200 - ratio * 0.070)
                    snd_choice = engine_high_sfx if ratio > 0.68 else (engine_mid_sfx if ratio > 0.25 or gas else engine_low_sfx)
                    play_sfx(snd_choice, clamp(0.15 + rpm_load * 0.32, 0.12, 0.48))

            cur_seg_i = int(((lap_pos * VISUAL_SCROLL_SCALE) % max(1.0, lap_len)) / (lap_len / float(max(1, len(segs))))) % len(segs)
            cur_curve = 0.0 if is_hw else segs[cur_seg_i][0]
            if kmh > 4.0 and not is_hw:
                rx -= cur_curve * 0.11 * clamp(ratio * 1.25, 0.20, 1.15) * dt
                road_off = clamp(road_off - cur_curve * 18.0 * clamp(ratio * 1.1, 0.25, 1.0) * dt, -260.0, 260.0)
            else:
                road_off += (0.0 - road_off) * min(1.0, 6.0 * dt)

            if kmh > 6.0 and abs(steer) > 0.04:
                target_drift = steer * 0.72 * min(1.0, 0.45 + ratio * 0.80)
                drift += (target_drift - drift) * min(1.0, 7.5 * dt)
                rx += steer * 0.95 * clamp(ratio * 0.95, 0.32, 0.92) * dt
            else:
                drift += (0.0 - drift) * min(1.0, 14.0 * dt)
                if abs(drift) < 0.02:
                    drift = 0.0

            hit_barrier = False
            if rx < -0.95:
                rx = -0.95
                hit_barrier = True
            elif rx > 0.95:
                rx = 0.95
                hit_barrier = True

            if hit_barrier and kmh > 35.0:
                kmh = max(35.0, kmh - 40.0 * dt)
                drift *= 0.52
                drift_acc = 0.0
                if motor_timer <= 0.02:
                    play_sfx(crash_sfx, 0.45)

            step_move = kmh * MPS_PER_KMH * TRACK_TIME_SCALE * dt
            lap_pos += step_move
            dist_m += step_move

            weaving_now = is_hw and abs(steer) > 0.04 and kmh > 85.0
            if weaving_now:
                weave_s += dt

            if kmh > 15.0:
                earn_money((0.65 + ratio * 2.4 + (0.85 if weaving_now else 0.0)) * dt)
            if is_hw and kmh > 20.0:
                w_mult = 1.45 if weaving_now else 1.0
                pts += int(max(1.0, (kmh / 35.0) * 28.0 * w_mult * dt))

            crashed = False
            if is_hw:
                update_highway_traffic(traffic, lap_len, dt)
                for tv in traffic:
                    rel_signed = (tv["pos"] - lap_pos + lap_len * 0.5) % lap_len - lap_len * 0.5
                    lat_diff = abs(tv["rx"] - rx)
                    if abs(rel_signed) < 42.0 and lat_diff < 0.072:
                        if shield_timer <= 0.0:
                            pts += int(drift_acc)
                            drift_acc = 0.0
                            earn_money(0.0)
                            if not dev_mode:
                                save_progress(money, unlocked_cars)
                            play_sfx(crash_sfx, 1.0)
                            pointers.clear()
                            state = "GAMEOVER"
                            crashed = True
                            break
                    elif not tv["near_done"] and -145.0 < rel_signed < -42.0 and lat_diff < 0.22 and kmh > 90.0:
                        tv["near_done"] = True
                        near_cnt += 1
                        pts += 200 if weaving_now else 150
                        earn_money(3.5 if weaving_now else 2.0)
                    elif rel_signed > 350.0:
                        tv["near_done"] = False

            if not crashed:
                if abs(drift) > 0.35 and kmh > 75.0:
                    drift_acc += abs(drift) * ratio * 350.0 * dt
                    earn_money(abs(drift) * ratio * 2.2 * dt)
                else:
                    pts += int(drift_acc)
                    drift_acc = 0.0

                if lap_pos >= lap_len:
                    lap_pos -= lap_len
                    if is_hw:
                        cur_lap += 1
                        earn_money(5.0)
                        if not dev_mode:
                            save_progress(money, unlocked_cars)
                    else:
                        lap_times.append(lap_time)
                        last_lap_sec, last_lap_banner, lap_time = lap_time, 3.0, 0.0
                        earn_money(8.0)
                        if not dev_mode:
                            save_progress(money, unlocked_cars)
                        play_sfx(lap_sfx, 0.85)
                        if cur_lap >= target_laps:
                            pts += int(drift_acc)
                            drift_acc = 0.0
                            if not dev_mode:
                                save_progress(money, unlocked_cars)
                            state = "FINISH"
                        else:
                            cur_lap += 1

            if state == "RACE":
                cam_mode = CAMERA_MODES[cam_mode_idx]
                draw_road_and_traffic(
                    MAPS[map_idx], segs, lap_pos, rx, road_off, lap_len,
                    traffic if is_hw else None,
                    cam_mode=cam_mode,
                )
                if cam_mode == "ARKA":
                    draw_pixel_car(VW // 2, VH - 115, car_idx, cfg, drift, brake, shielded=(is_hw and shield_timer > 0.0))
                    draw_kmh_gauge(kmh, car_top_kmh, gear)
                elif cam_mode == "ICERDEN":
                    draw_cockpit_overlay(car_idx, cfg, steer, drift, kmh, car_top_kmh, gear)
                else:
                    draw_hood_overlay(cfg)
                    draw_kmh_gauge(kmh, car_top_kmh, gear)

                draw_pause_button(btn_pause)
                draw_button(btn_cam, f"KAM: {cam_mode}", font_badge, (52, 68, 98))

                map_name = MAPS[map_idx]["name"]
                cur_pts = pts + int(drift_acc)
                if is_hw:
                    draw_highway_hud_panel(hud_panel_rect, cur_pts, lap_time, weave_s, money, cam_mode)
                else:
                    draw_minimap(minimap_rect, minimap_pts, lap_pos, lap_len)
                    info_lbl = font_xs.render(f"{map_name} T:{cur_lap}/{target_laps} {lap_time:04.1f}s P:{cur_pts} ${money}", True, (255, 255, 255))
                    canvas.blit(info_lbl, (VW - info_lbl.get_width() - 14, 140))

                if is_hw and shield_timer > 0.0:
                    sh_lbl = font_xs.render(f"DOGUS KORUMASI: {shield_timer:.1f}s", True, (115, 235, 255))
                    canvas.blit(sh_lbl, sh_lbl.get_rect(center=(VW // 2, 84)))

                if last_lap_sec is not None and last_lap_banner > 0.0:
                    bl = font_xs.render(f"TUR {len(lap_times)} BITTI: {last_lap_sec:.1f}s", True, (120, 255, 160))
                    canvas.blit(bl, bl.get_rect(center=(VW // 2, 114)))

                draw_control_pad(btn_left, "<", font_md, steer < -0.1, kind="dir")
                draw_control_pad(btn_right, ">", font_md, steer > 0.1, kind="dir")
                draw_control_pad(btn_brake, "FREN", font_xs, brake, kind="brake")
                draw_control_pad(btn_gas, "GAZ", font_xs, gas, kind="gas")
        elif state == "PAUSE":
            cam_mode = CAMERA_MODES[cam_mode_idx]
            draw_road_and_traffic(
                MAPS[map_idx], segs, lap_pos, rx, road_off, get_track_world_len(MAPS[map_idx]),
                traffic if MAPS[map_idx]["kind"] == "highway" else None,
                cam_mode=cam_mode,
            )
            pygame.draw.rect(canvas, (18, 22, 32), (VW // 2 - 192, VH // 2 - 108, 384, 246), border_radius=12)
            pygame.draw.rect(canvas, (230, 236, 248), (VW // 2 - 192, VH // 2 - 108, 384, 246), 2, border_radius=12)
            p_title = font_md.render("DURAKLATILDI", True, (255, 210, 65))
            canvas.blit(p_title, p_title.get_rect(center=(VW // 2, VH // 2 - 66)))
            draw_button(btn_pause_resume, "GERI DON", font_sm, (40, 150, 75))
            draw_button(btn_pause_menu, "MENU", font_sm, (145, 45, 45))
        elif state == "GAMEOVER":
            h = font_lg.render("OYUN BITTI", True, (255, 75, 75))
            canvas.blit(h, h.get_rect(center=(VW // 2, 70)))
            sc_lbl = font_md.render(f"SKOR: {pts}   |   PARA: ${money}", True, (255, 215, 70))
            canvas.blit(sc_lbl, sc_lbl.get_rect(center=(VW // 2, 148)))
            d1 = font_sm.render(f"SURE: {lap_time:.1f}s   |   MAKAS: {weave_s:.1f}s", True, (240, 244, 250))
            canvas.blit(d1, d1.get_rect(center=(VW // 2, 208)))
            d2 = font_sm.render(f"MAX HIZ: {int(top_kmh)} KM/H   |   YAKIN GECIS: {near_cnt}", True, (150, 240, 180))
            canvas.blit(d2, d2.get_rect(center=(VW // 2, 254)))
            draw_button(btn_over_retry, "TEKRAR DENE", font_sm, (40, 150, 75))
            draw_button(btn_over_menu, "ANA MENU", font_sm, (65, 75, 95))
        elif state == "FINISH":
            h = font_md.render("YARIS BITTI", True, (255, 210, 65))
            canvas.blit(h, h.get_rect(center=(VW // 2, 54)))
            fin_summary = f"{MAPS[map_idx]['name']} | {CARS[car_idx]['name']} | PARA: ${money}"
            sm = font_sm.render(fin_summary, True, (255, 255, 255))
            canvas.blit(sm, sm.get_rect(center=(VW // 2, 112)))
            for idx, l_sec in enumerate(lap_times[:5], start=1):
                lr = font_sm.render(f"TUR {idx}: {l_sec:.1f}s", True, (150, 245, 175))
                canvas.blit(lr, lr.get_rect(center=(VW // 2, 148 + idx * 40)))
            draw_button(btn_fin_menu, "ANA MENU", font_sm, (40, 150, 75))

        if (SW, SH) != (VW, VH):
            pygame.transform.scale(canvas, (SW, SH), screen)
        else:
            screen.blit(canvas, (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    main()
