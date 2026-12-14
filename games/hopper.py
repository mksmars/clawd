"""Window Hopper: a platformer across the tops of real windows."""

import math
import random

import sprites
from i18n import t
from ui import GOLD

from .common import GameOverlay, VK_A, VK_D, VK_LEFT, VK_RIGHT, VK_SPACE, VK_UP

DURATION = 60.0
COOKIES = 4


class HopperGame(GameOverlay):
    game_id = "hopper"
    hint_key = "arcade.hopper.hint"

    def __init__(self, pet):
        super().__init__(pet)
        self.s = sprites.S
        self.half_w = 6 * self.s
        self.half_h = 8 * self.s
        self.accel = 2700 * self.u
        self.max_speed = 310 * self.u
        self.gravity = 2100 * self.u
        self.jump_speed = 840 * self.u

        self.plats = self.platforms_local(refresh=True)
        self.prev_plats = dict(self.plats)
        self.plats_at = 0.0
        self.clouds = []
        self.ensure_platforms()

        self.x = self.width * 0.5
        self.y = self.height * 0.5
        self.vx = 0.0
        self.vy = 0.0
        self.on = None
        self.coyote = 0.0
        self.respawn()

        self.left_time = DURATION
        self.finished_round = False
        self.best_initial = self.best
        self.cookies = []
        self.sparkles = []
        self.message = ""
        self.message_until = 0.0
        for _ in range(COOKIES):
            self.spawn_cookie()

    # --------------------------------------------------------------- platforms

    def ensure_platforms(self):
        """Guarantee something to jump on when the desktop has no windows."""
        windows = [key for key in self.plats if not isinstance(key, tuple)]
        if len(windows) >= 2:
            self.clouds = []
            return
        if self.clouds:
            for idx, (key, rect) in enumerate(self.clouds):
                self.plats[key] = rect
            return
        self.clouds = []
        for i, frac in enumerate((0.34, 0.53, 0.71)):
            w = 260 * self.u
            cx = self.width * (0.28 + 0.24 * i)
            top = self.height * frac
            key = ("cloud", i)
            rect = (cx - w / 2, top, cx + w / 2, top + 60 * self.u)
            self.clouds.append((key, rect))
            self.plats[key] = rect

    def refresh_platforms(self):
        new = self.platforms_local(refresh=True)
        for key, rect in new.items():
            old = self.prev_plats.get(key)
            if old is not None and key == self.on:
                self.x += rect[0] - old[0]
                self.y += rect[1] - old[1]
        self.prev_plats = dict(new)
        self.plats = new
        self.ensure_platforms()
        for cookie in self.cookies:
            rect = self.plats.get(cookie.get("key"))
            if rect is not None:
                cookie["x"] = rect[0] + cookie["ox"]
                cookie["y"] = rect[1] + cookie["oy"]
        if self.on is not None and self.on not in self.plats:
            self.on = None

    @staticmethod
    def _is_ground(key):
        return isinstance(key, tuple) and key and key[0] == "ground"

    # ------------------------------------------------------------------ spawns

    def respawn(self):
        options = []
        for key, (l, top, r, b) in self.plats.items():
            if r - l < 120 * self.u or top < 40 * self.u:
                continue
            options.append((key, l, top, r))
        preferred = [o for o in options if not self._is_ground(o[0])]
        if preferred:
            options = preferred
        if not options:
            self.x = self.width / 2
            self.y = self.height * 0.6
            self.vx = self.vy = 0.0
            self.on = None
            return
        key, l, top, r = random.choice(options)
        self.x = (l + r) / 2
        self.y = top
        self.vx = self.vy = 0.0
        self.on = key
        self.coyote = 0.12

    def spawn_cookie(self):
        for _ in range(30):
            key, (l, top, r, b) = random.choice(list(self.plats.items()))
            if r - l < 90 * self.u or top < 60 * self.u:
                continue
            x = random.uniform(l + 26 * self.u, r - 26 * self.u)
            y = top - 46 * self.u
            if y < 70 * self.u:
                continue
            if any(math.hypot(x - c["x"], y - c["y"]) < 90 * self.u
                   for c in self.cookies):
                continue
            self.cookies.append({"x": x, "y": y,
                                 "key": key, "ox": x - l, "oy": y - top,
                                 "phase": random.uniform(0, math.tau)})
            return

    # ------------------------------------------------------------------- logic

    def step(self, dt):
        if self.platforms_due(0.18):
            self.refresh_platforms()

        left = self.keys.down(VK_LEFT) or self.keys.down(VK_A)
        right = self.keys.down(VK_RIGHT) or self.keys.down(VK_D)
        if left and not right:
            self.vx -= self.accel * dt
        elif right and not left:
            self.vx += self.accel * dt
        else:
            self.vx *= math.exp(-11 * dt)
        self.vx = max(-self.max_speed, min(self.max_speed, self.vx))

        if self.keys.pressed(VK_SPACE) or self.keys.pressed(VK_UP):
            if self.on is not None or self.coyote > 0:
                self.vy = -self.jump_speed
                self.on = None
                self.coyote = 0.0

        self.vy = min(self.vy + self.gravity * dt, 1900 * self.u)
        self.x += self.vx * dt
        prev_bottom = self.y
        self.y += self.vy * dt

        if self.vy >= 0:
            landing = None
            for key, (l, top, r, b) in self.plats.items():
                if self.x + self.half_w * 0.55 <= l:
                    continue
                if self.x - self.half_w * 0.55 >= r:
                    continue
                if prev_bottom <= top + 4 * self.u and self.y >= top:
                    if landing is None or top < landing[1]:
                        landing = (key, top)
            if landing is not None:
                self.on = landing[0]
                self.y = landing[1]
                self.vy = 0.0
                self.coyote = 0.12
        else:
            self.on = None

        if self.on is not None:
            self.coyote = 0.12
        else:
            self.coyote = max(0.0, self.coyote - dt)

        if self.on is not None:
            rect = self.plats.get(self.on)
            if rect is not None and not (rect[0] - 2 * self.u
                                         <= self.x <= rect[2] + 2 * self.u):
                self.on = None

        half = self.half_w
        self.x = max(half, min(self.width - half, self.x))

        if self.y > self.height + 80 * self.u:
            self.left_time = max(0.0, self.left_time - 3.0)
            self.message = t("arcade.oops")
            self.message_until = self.t + 1.4
            self.respawn()

        for cookie in self.cookies:
            cookie["phase"] += dt * 2.4
            bob = math.sin(cookie["phase"]) * 3 * self.u
            if math.hypot(self.x - cookie["x"],
                          (self.y - 4 * self.s) - (cookie["y"] + bob)) < 19 * self.u:
                cookie["dead"] = True
                self.score += 1
                self.sparkles.append({"x": cookie["x"], "y": cookie["y"],
                                      "life": 0.5})
        if any("dead" in c for c in self.cookies):
            self.cookies = [c for c in self.cookies if "dead" not in c]
            self.spawn_cookie()

        for sparkle in self.sparkles:
            sparkle["life"] -= dt
            sparkle["y"] -= 30 * dt
        self.sparkles = [s for s in self.sparkles if s["life"] > 0]

        self.left_time -= dt
        if self.left_time <= 0:
            self.left_time = 0
            self.finished_round = True
            best_text = str(max(self.best_initial, self.score))
            lines = [
                t("arcade.result_cookies", n=self.score),
                t("arcade.result_best", n=best_text),
            ]
            if self.score > self.best_initial:
                lines.append(t("arcade.new_best"))
            self.finish(t("arcade.time_up"), lines)
            return

    # ----------------------------------------------------------------- render

    def draw_clouds(self):
        for key, (l, top, r, b) in self.clouds:
            cv = self.cv
            h = 16 * self.u
            cv.create_oval(l, top - h, l + 2 * h, top + h,
                           fill="#202834", outline="#2b3442")
            cv.create_oval(r - 2 * h, top - h, r, top + h,
                           fill="#202834", outline="#2b3442")
            cv.create_oval(l + 6 * self.u, top - 1.5 * h,
                           r - 6 * self.u, top + h,
                           fill="#202834", outline="#2b3442")

    def draw_scene(self):
        self.draw_clouds()
        for cookie in self.cookies:
            bob = math.sin(cookie["phase"]) * 3 * self.u
            self.icon("cookie", cookie["x"], cookie["y"] + bob,
                      max(2, int(round(2.6 * self.u))))
        for sparkle in self.sparkles:
            r = 3 * self.u
            self.cv.create_oval(sparkle["x"] - r, sparkle["y"] - r,
                                sparkle["x"] + r, sparkle["y"] + r,
                                fill=GOLD, outline="")

        speed = abs(self.vx)
        if self.on is None:
            frame = 1 if self.vy < 0 else 0
        elif speed > 20 * self.u:
            frame = int(self.t * 9) % 2
        else:
            frame = 0
        look = 1 if self.vx > 15 * self.u else (-1 if self.vx < -15 * self.u else 0)
        if self.on is not None:
            self.draw_shadow(self.x, self.y, 9 * self.s)
        self.draw_clawd(self.x, self.y, self.s, frame=frame, look=look)

        if self.message and self.t < self.message_until:
            self.chip(self.width / 2, 92 * self.u, self.message,
                      self.f_body, "#F2545B")

    def hud_text(self):
        return t("arcade.hud_hopper", score=self.score,
                 time=int(math.ceil(self.left_time)))

    def save_result(self):
        self.report(counts={"cookies": self.score},
                    best=self.score if self.finished_round and self.score > 0 else None)
