"""Desktop golf: a real ball, real bounces, three holes on the desktop."""

import math
import random

from i18n import t
from ui import FAINT, GOLD

from .common import GameOverlay

HOLES = 3


class BallPhysics:
    """Small circle-vs-rectangle solver used by the golf ball.

    The ball is integrated in substeps so fast shots cannot tunnel through a
    window, and every substep resolves overlap with the nearest window edge
    before the next one starts.  That keeps bounces stable and makes the cup
    check reliable instead of relying on a single frame overlap test.
    """

    def __init__(self, x, y, radius, u):
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.r = radius
        self.u = u
        self.gravity = 1950 * u
        self.restitution = 0.44
        self.air_drag = 0.32
        self.roll_drag = 1.2
        self.capture_speed = 460 * u
        self.wind = 0.0
        self.on_ground = False
        self.holed = False
        self.cup = None

    def speed(self):
        return math.hypot(self.vx, self.vy)

    def advance(self, dt, plats):
        if self.holed:
            return
        steps = int(math.ceil(self.speed() * dt / (self.r * 0.55)))
        steps = max(1, min(14, steps))
        h = dt / steps
        for _ in range(steps):
            self.vy += self.gravity * h
            self.vx += self.wind * h
            drag = math.exp(-self.air_drag * h)
            self.vx *= drag
            self.vy *= drag
            self.x += self.vx * h
            self.y += self.vy * h
            self.check_cup()
            if self.holed:
                return
            self.collide(plats, h)

    def check_cup(self):
        cup = self.cup
        if not cup:
            return
        dx = abs(self.x - cup["x"])
        if dx > cup["radius"] - self.r * 0.3:
            return
        if not (cup["y"] - self.r * 1.8 <= self.y
                <= cup["y"] + cup["radius"] * 2.2):
            return
        if self.speed() <= self.capture_speed or self.y > cup["y"] + 1:
            self.holed = True
            self.vx = self.vy = 0.0

    def collide(self, plats, h):
        self.on_ground = False
        for key, rect in plats.items():
            hit = GameOverlay.circle_rect(self.x, self.y, self.r, rect)
            if hit is None:
                continue
            nx, ny, pen = hit
            self.x += nx * pen
            self.y += ny * pen
            vn = self.vx * nx + self.vy * ny
            if vn < 0:
                self.vx -= (1.0 + self.restitution) * vn * nx
                self.vy -= (1.0 + self.restitution) * vn * ny
            if ny < -0.7:
                self.on_ground = True
                if abs(self.vy) < 48 * self.u:
                    self.vy = 0.0
        if self.on_ground:
            self.vx *= math.exp(-self.roll_drag * h)
            if abs(self.vx) < 4 * self.u:
                self.vx = 0.0


class GolfGame(GameOverlay):
    game_id = "golf"
    hint_key = "arcade.golf.hint"
    lower_is_better = True

    def __init__(self, pet):
        super().__init__(pet)
        self.plats = self.platforms_local(refresh=True)
        self.plats_at = 0.0
        self.ml, self.mt, self.mr, self.mb = self.monitor_local(pet.x)
        self.ground = min(self.mb, self.height) - 10 * self.u
        self.green_key = ("green", pet.monitor_index(pet.x))
        self.plats[self.green_key] = (
            self.ml, self.ground, self.mr, self.ground + 400 * self.u,
        )
        self.ball_r = 8 * self.u
        self.start_x = self.ml + (self.mr - self.ml) * 0.28
        self.start_y = self.ground - self.ball_r
        self.ball = BallPhysics(self.start_x, self.start_y,
                                self.ball_r, self.u)
        self.hole_index = 0
        self.strokes = 0
        self.total_strokes = 0
        self.holes_done = 0
        self.finished_round = False
        self.best_initial = self.best
        self.phase = "aim"
        self.aiming = False
        self.aim_pos = None
        self.trail = []
        self.message = ""
        self.message_until = 0.0
        self.sunk_until = 0.0
        self.settle = 0.0
        self.cup = None
        self.cup_key = None
        self.cup_radius = 18 * self.u
        self.wind = 0.0
        self.place_hole()

    # ------------------------------------------------------------------ holes

    @staticmethod
    def is_ground(key):
        return (isinstance(key, tuple) and key
                and key[0] in ("ground", "green"))

    def hole_candidates(self, ground_only=False):
        result = []
        for key, (l, top, r, b) in self.plats.items():
            if r - l < 170 * self.u:
                continue
            ground = self.is_ground(key)
            if ground_only and not ground:
                continue
            if not ground_only and ground:
                continue
            if ground:
                if top < 100 * self.u:
                    continue
            else:
                if top < 120 * self.u or top > self.height - 120 * self.u:
                    continue
                if abs(top - self.start_y) < 90 * self.u:
                    continue
            result.append((key, l, top, r))
        return result

    def place_hole(self):
        self.strokes = 0
        self.phase = "aim"
        self.aiming = False
        self.settle = 0.0
        self.trail = []
        self.ball = BallPhysics(self.start_x, self.start_y,
                                self.ball_r, self.u)
        self.wind = random.uniform(-24, 24) * self.u
        self.ball.wind = self.wind

        want_ground = self.hole_index == 0
        candidates = self.hole_candidates(ground_only=want_ground)
        if not candidates:
            candidates = self.hole_candidates(ground_only=False)
        if not candidates:
            candidates = self.hole_candidates(ground_only=True)

        cup = None
        for _ in range(40):
            if not candidates:
                break
            key, l, top, r = random.choice(candidates)
            margin = 46 * self.u
            if self.is_ground(key):
                low = self.start_x + 280 * self.u
                high = min(self.start_x + 620 * self.u, r - margin)
                if high <= low:
                    continue
                cx = random.uniform(low, high)
            else:
                cx = random.uniform(l + margin, r - margin)
                if abs(cx - self.start_x) > 900 * self.u:
                    continue
            if abs(cx - self.start_x) < 260 * self.u:
                continue
            cup = {"key": key, "x": cx, "y": top}
            break
        if cup is None:
            key = self.green_key if self.green_key in self.plats else next(
                iter(self.plats))
            l, top, r, b = self.plats[key]
            cup = {"key": key, "x": min(r - 40 * self.u,
                                       self.start_x + 420 * self.u),
                   "y": top}
        self.cup = {
            "x": cup["x"], "y": cup["y"], "radius": self.cup_radius,
        }
        self.cup_key = cup["key"]
        self.ball.cup = self.cup
        self.strokes = 0
        self.message = t("arcade.hole", hole=self.hole_index + 1, total=HOLES)
        self.message_until = self.t + 2.0

    def next_hole(self):
        self.hole_index += 1
        if self.hole_index >= HOLES:
            self.finished_round = True
            old_best = self.best_initial
            if old_best:
                best_value = min(old_best, self.total_strokes)
            else:
                best_value = self.total_strokes
            lines = [
                t("arcade.result_holes", n=HOLES),
                t("arcade.result_strokes", n=self.total_strokes),
                t("arcade.result_best", n=best_value),
            ]
            if self.total_strokes > 0 and (old_best == 0
                                           or self.total_strokes < old_best):
                lines.append(t("arcade.new_best"))
            self.finish(t("arcade.round_done"), lines)
            return
        self.place_hole()

    def sink(self):
        self.phase = "sunk"
        self.sunk_until = self.t + 1.5
        hole_no = self.hole_index + 1
        self.total_strokes += self.strokes
        self.holes_done += 1
        self.message = t("arcade.sunk", n=self.strokes)
        self.message_until = self.sunk_until
        self.cup["hole_no"] = hole_no

    def out_of_bounds(self):
        self.strokes += 1
        self.message = t("arcade.ob")
        self.message_until = self.t + 1.6
        self.phase = "aim"
        self.aiming = False
        self.settle = 0.0
        self.trail = []
        self.ball = BallPhysics(self.start_x, self.start_y,
                                self.ball_r, self.u)
        self.ball.wind = self.wind
        self.ball.cup = self.cup

    # ------------------------------------------------------------------ input

    def press(self, x, y):
        if self.phase != "aim" or self.ball.holed:
            return
        if math.hypot(x - self.ball.x, y - self.ball.y) <= 40 * self.u:
            self.aiming = True
            self.aim_pos = (x, y)

    def motion(self, x, y):
        if self.aiming:
            self.aim_pos = (x, y)

    def release(self, x, y):
        if not self.aiming:
            return
        self.aiming = False
        self.aim_pos = None
        dx = self.ball.x - x
        dy = self.ball.y - y
        pull = math.hypot(dx, dy)
        if pull < 12 * self.u:
            return
        power = min(pull, 220 * self.u) * 7.0
        self.ball.vx = dx / pull * power
        self.ball.vy = dy / pull * power
        self.ball.holed = False
        self.strokes += 1
        self.settle = 0.0
        self.phase = "fly"
        self.trail = []

    # ------------------------------------------------------------------- step

    def step(self, dt):
        if self.phase == "aim":
            if self.platforms_due(0.5):
                old_cup_rect = self.plats.get(self.cup_key)
                self.plats = self.platforms_local(refresh=True)
                self.plats[self.green_key] = (
                    self.ml, self.ground, self.mr,
                    self.ground + 400 * self.u,
                )
                new_cup_rect = self.plats.get(self.cup_key)
                if (self.cup is not None and old_cup_rect is not None
                        and new_cup_rect is not None):
                    self.cup["x"] += new_cup_rect[0] - old_cup_rect[0]
                    self.cup["y"] += new_cup_rect[1] - old_cup_rect[1]
                if self.cup_key not in self.plats:
                    self.place_hole()
                    return
        elif self.phase == "fly":
            self.ball.advance(dt, self.plats)
            if self.ball.holed:
                self.sink()
                return
            if (self.ball.y > self.height + 90 * self.u
                    or self.ball.x < -90 * self.u
                    or self.ball.x > self.width + 90 * self.u):
                self.out_of_bounds()
                return
            self.trail.append((self.ball.x, self.ball.y))
            if len(self.trail) > 26:
                self.trail.pop(0)
            if self.ball.on_ground and self.ball.speed() < 14 * self.u:
                self.settle += dt
                if self.settle > 0.25:
                    self.phase = "aim"
                    self.aiming = False
                    self.trail = []
            else:
                self.settle = 0.0
        elif self.phase == "sunk":
            if self.t >= self.sunk_until:
                self.next_hole()

    # ----------------------------------------------------------------- render

    def draw_cup(self):
        if self.cup is None:
            return
        cv = self.cv
        cx, cy = self.cup["x"], self.cup["y"]
        rx = self.cup_radius
        ry = rx * 0.52
        cv.create_oval(cx - rx - 2 * self.u, cy - ry - 2 * self.u,
                       cx + rx + 2 * self.u, cy + ry + 2 * self.u,
                       outline="#F5F7FA", width=1)
        cv.create_oval(cx - rx, cy - ry, cx + rx, cy + ry,
                       fill="#0A0A10", outline="#3A3A4A")
        cv.create_oval(cx - rx * 0.65, cy - ry * 0.6,
                       cx + rx * 0.65, cy + ry * 0.55,
                       fill="#05060a", outline="")
        pole = 54 * self.u
        cv.create_line(cx, cy - ry, cx, cy - pole,
                       fill="#D9D9E3", width=max(1, int(1.6 * self.u)))
        cv.create_polygon(cx, cy - pole, cx + 26 * self.u, cy - pole + 9 * self.u,
                          cx, cy - pole + 18 * self.u,
                          fill="#DA7756", outline="")

    def draw_ball(self):
        b = self.ball
        if self.phase == "sunk":
            return
        cv = self.cv
        k = 1.0
        if self.phase == "aim":
            k = 0.5 + 0.5 * math.sin(self.t * 4.0)
        ring = b.r + 9 * self.u + k * 5 * self.u
        cv.create_oval(b.x - ring, b.y - ring, b.x + ring, b.y + ring,
                       outline=GOLD if self.phase == "aim" else "#5a6374",
                       width=max(1, int(self.u)))
        cv.create_oval(b.x - b.r + 2 * self.u, b.y - b.r + 3 * self.u,
                       b.x + b.r + 2 * self.u, b.y + b.r + 3 * self.u,
                       fill="#0b0d12", outline="")
        cv.create_oval(b.x - b.r, b.y - b.r, b.x + b.r, b.y + b.r,
                       fill="#F5F7FA", outline="#9aa3b2")
        cv.create_oval(b.x - b.r * 0.45, b.y - b.r * 0.55,
                       b.x + b.r * 0.1, b.y - b.r * 0.05,
                       fill="#FFFFFF", outline="")

    def draw_aim(self):
        if not self.aiming or self.aim_pos is None:
            return
        b = self.ball
        px, py = self.aim_pos
        dx = b.x - px
        dy = b.y - py
        pull = math.hypot(dx, dy)
        cv = self.cv
        cv.create_line(b.x, b.y, px, py, fill="#5a6374", dash=(3, 3))
        if pull < 1:
            return
        power = min(pull, 220 * self.u) / (220 * self.u)
        speed = min(pull, 220 * self.u) * 7.0
        color = "#8FD3C7" if power < 0.55 else ("#E9C46A" if power < 0.85
                                                else "#F2545B")
        start_x = b.x
        start_y = b.y
        end_x = b.x + dx / pull * (50 * self.u + 70 * self.u * power)
        end_y = b.y + dy / pull * (50 * self.u + 70 * self.u * power)
        cv.create_line(start_x, start_y, end_x, end_y, fill=color,
                       width=max(2, int(4 * self.u)),
                       arrow="last", arrowshape=(14 * self.u, 16 * self.u,
                                                 8 * self.u))

        # dashed preview of the flight path
        step = 0.045
        vx = dx / pull * speed
        vy = dy / pull * speed
        x, y = b.x, b.y
        for i in range(90):
            vy += self.ball.gravity * step
            vx += self.wind * step
            x += vx * step
            y += vy * step
            if i % 4 == 3:
                r = 3 * self.u
                cv.create_oval(x - r, y - r, x + r, y + r,
                               fill=FAINT, outline="")
            if y > self.height + 40 or x < -40 or x > self.width + 40:
                break

    def draw_scene(self):
        cv = self.cv
        for i, (x, y) in enumerate(self.trail):
            r = (1.0 + i / len(self.trail)) * 2.4 * self.u
            cv.create_oval(x - r, y - r, x + r, y + r,
                           fill="#3a4150", outline="")
        self.draw_cup()
        if self.phase == "sunk":
            cx, cy = self.cup["x"], self.cup["y"]
            cv.create_oval(cx - self.ball_r, cy - self.ball_r + 2 * self.u,
                           cx + self.ball_r, cy + self.ball_r + 2 * self.u,
                           fill="#F5F7FA", outline="#9aa3b2")
        else:
            self.draw_ball()
        self.draw_aim()
        if self.message and self.t < self.message_until:
            self.chip(self.width / 2, 92 * self.u, self.message,
                      self.f_body, GOLD)

    def hud_text(self):
        if abs(self.wind) < 3 * self.u:
            wind = t("arcade.wind_calm")
        else:
            wind = f"{'←' if self.wind < 0 else '→'} " \
                   f"{abs(self.wind) / self.u:.0f}"
        return t("arcade.hud_golf", hole=self.hole_index + 1, total=HOLES,
                 strokes=self.strokes, wind=wind)

    def save_result(self):
        self.report(
            counts={"holes": self.holes_done},
            best=self.total_strokes
            if self.finished_round and self.total_strokes > 0 else None,
        )
