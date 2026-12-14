"""Taskbar fishing: cast a line from the work-area edge, hook the bite."""

import math
import random

import sprites
from i18n import t
from ui import GOLD

from .common import GameOverlay, VK_SPACE

FISH = (
    ("minnow", 1, 46, "#9BC7E4"),
    ("perch", 3, 28, "#E4C07A"),
    ("carp", 5, 18, "#C98A4B"),
    ("golden", 12, 8, "#E9C46A"),
)

DURATION = 45.0


class FishingGame(GameOverlay):
    game_id = "fishing"
    hint_key = "arcade.fishing.hint"

    def __init__(self, pet):
        super().__init__(pet)
        ml, mt, mr, mb = self.monitor_local(pet.x)
        self.ml, self.mt, self.mr, self.mb = ml, mt, mr, mb
        self.ground = min(mb, self.height) - 8 * self.u
        self.s = sprites.S
        self.half_h = 8 * self.s

        self.pet_x = ml + (mr - ml) * 0.32
        self.pet_bottom = self.ground
        self.state = "idle"
        self.state_at = 0.0
        self.left_time = DURATION
        self.caught = 0
        self.fish_count = 0
        self.finished_round = False
        self.best_initial = self.best
        self.bobber = None
        self.cast_from = None
        self.cast_to = None
        self.cast_t = 0.0
        self.bite_at = 0.0
        self.bite_left = 0.0
        self.ripples = []
        self.floaters = []
        self.ambient = []
        self.spawn_ambient()

    # ------------------------------------------------------------------ setup

    def spawn_ambient(self):
        self.ambient = []
        for _ in range(5):
            self.ambient.append({
                "x": random.uniform(self.ml + 20, self.mr - 20),
                "y": random.uniform(self.ground - 54 * self.u,
                                    self.ground - 12 * self.u),
                "vx": random.choice((-1, 1)) * random.uniform(9, 26) * self.u,
                "size": random.uniform(4, 8) * self.u,
                "phase": random.uniform(0, math.tau),
                "color": random.choice(("#54657e", "#4b5a70", "#5f7089")),
            })

    # ------------------------------------------------------------------ input

    def action(self):
        if self.state == "idle":
            self.cast()
        elif self.state == "wait":
            self.state = "spooked"
            self.state_at = self.t
            self.floaters.append({
                "text": t("arcade.too_early"), "color": "#F2545B",
                "x": self.bobber[0], "y": self.bobber[1] - 34 * self.u,
                "life": 1.1,
            })
            self.bite_at = self.t + random.uniform(1.6, 3.0)
        elif self.state == "bite":
            self.catch()

    def press(self, x, y):
        near_pet = (abs(x - self.pet_x) < 34 * self.u
                    and self.ground - 54 * self.u < y < self.ground + 8 * self.u)
        near_bobber = self.bobber is not None and math.hypot(
            x - self.bobber[0], y - self.bobber[1]) < 34 * self.u
        if near_pet or near_bobber:
            self.action()

    # ------------------------------------------------------------------ logic

    def cast(self):
        self.state = "cast"
        self.state_at = self.t
        self.cast_t = 0.0
        self.cast_from = (self.pet_x + 10 * self.u,
                          self.ground - 16 * self.u)
        target_x = random.uniform(self.pet_x + 150 * self.u,
                                  min(self.pet_x + 480 * self.u,
                                      self.mr - 40 * self.u))
        self.cast_to = (target_x, self.ground - 9 * self.u)
        self.bobber = list(self.cast_from)

    def waiting(self):
        self.state = "wait"
        self.state_at = self.t
        self.bobber = list(self.cast_to)
        self.bite_at = self.t + random.uniform(1.1, 3.8)
        self.ripples.append({
            "x": self.bobber[0], "y": self.bobber[1],
            "r": 3 * self.u, "life": 0.8, "max": 0.8,
        })

    def bite(self):
        self.state = "bite"
        self.state_at = self.t
        self.bite_left = 1.15
        self.ripples.append({
            "x": self.bobber[0], "y": self.bobber[1],
            "r": 4 * self.u, "life": 0.7, "max": 0.7,
        })

    def catch(self):
        total = sum(item[2] for item in FISH)
        roll = random.uniform(0, total)
        fish_id, points, _, color = FISH[0]
        for fish_id, points, weight, color in FISH:
            if roll < weight:
                break
            roll -= weight
        self.caught += 1
        self.score += points
        name = t(f"fish.{fish_id}")
        self.floaters.append({
            "text": t("arcade.caught", fish=name, points=points),
            "color": color,
            "x": self.bobber[0], "y": self.bobber[1] - 30 * self.u,
            "life": 1.5,
        })
        for _ in range(3):
            self.ripples.append({
                "x": self.bobber[0], "y": self.bobber[1],
                "r": random.uniform(4, 8) * self.u,
                "life": 0.8, "max": 0.8,
            })
        self.state = "caught"
        self.state_at = self.t

    def step(self, dt):
        if self.state != "caught":
            self.left_time -= dt
            if self.left_time <= 0:
                self.left_time = 0
                self.finished_round = True
                self.state = "idle"
                self.bobber = None
                best_text = str(max(self.best_initial, self.score))
                lines = [
                    t("arcade.result_fish", n=self.caught),
                    t("arcade.result_score", n=self.score),
                    t("arcade.result_best", n=best_text),
                ]
                if self.score > self.best_initial and self.score > 0:
                    lines.append(t("arcade.new_best"))
                self.finish(t("arcade.time_up"), lines)
                return

        if self.state == "cast":
            self.cast_t += dt
            k = min(1.0, self.cast_t / 0.34)
            x = self.cast_from[0] + (self.cast_to[0] - self.cast_from[0]) * k
            y = (self.cast_from[1] + (self.cast_to[1] - self.cast_from[1]) * k
                 - math.sin(math.pi * k) * 80 * self.u)
            self.bobber = [x, y]
            if k >= 1.0:
                self.waiting()
        elif self.state == "wait":
            self.bobber[1] = self.cast_to[1] + math.sin(self.t * 3.0) * 1.5 * self.u
            if self.t >= self.bite_at:
                self.bite()
        elif self.state == "bite":
            self.bite_left -= dt
            self.bobber[1] = self.cast_to[1] + 6 * self.u
            if self.bite_left <= 0:
                self.state = "spooked"
                self.state_at = self.t
                self.floaters.append({
                    "text": t("arcade.got_away"), "color": "#8b95a7",
                    "x": self.bobber[0], "y": self.bobber[1] - 30 * self.u,
                    "life": 1.2,
                })
                self.bite_at = self.t + random.uniform(1.4, 2.6)
        elif self.state == "spooked":
            if self.t - self.state_at > 0.9:
                self.waiting()
        elif self.state == "caught":
            if self.t - self.state_at > 0.8:
                self.state = "idle"
                self.bobber = None

        if self.keys.pressed(VK_SPACE):
            self.action()

        for fish in self.ambient:
            fish["x"] += fish["vx"] * dt
            fish["phase"] += dt * 1.7
            if fish["x"] < self.ml - 30 * self.u:
                fish["x"] = self.mr + 20 * self.u
            elif fish["x"] > self.mr + 30 * self.u:
                fish["x"] = self.ml - 20 * self.u

        for ripple in self.ripples:
            ripple["life"] -= dt
            ripple["r"] += dt * 26 * self.u
        self.ripples = [r for r in self.ripples if r["life"] > 0]

        for floater in self.floaters:
            floater["life"] -= dt
            floater["y"] -= dt * 22 * self.u
        self.floaters = [f for f in self.floaters if f["life"] > 0]

    # ----------------------------------------------------------------- render

    def fish_shape(self, x, y, size, color, direction):
        cv = self.cv
        body = cv.create_oval(x - size, y - size * 0.45,
                              x + size, y + size * 0.45,
                              fill=color, outline="")
        tail_x = x - direction * size
        cv.create_polygon(
            tail_x, y,
            tail_x - direction * size * 0.8, y - size * 0.5,
            tail_x - direction * size * 0.8, y + size * 0.5,
            fill=color, outline="",
        )
        cv.create_oval(x + direction * size * 0.45, y - size * 0.16,
                       x + direction * size * 0.68, y + size * 0.07,
                       fill="#0e1117", outline="")
        return body

    def draw_fish(self):
        for fish in self.ambient:
            bob = math.sin(fish["phase"]) * 2.2 * self.u
            self.fish_shape(fish["x"], fish["y"] + bob, fish["size"],
                            fish["color"], 1 if fish["vx"] > 0 else -1)

    def draw_pier(self):
        cv = self.cv
        px, py = self.pet_x, self.ground
        cv.create_rectangle(px - 60 * self.u, py - 3 * self.u,
                            px + 60 * self.u, py + 3 * self.u,
                            fill="#3a2f28", outline="")
        for i in range(6):
            x = px - 50 * self.u + i * 20 * self.u
            cv.create_line(x, py - 3 * self.u, x, py + 3 * self.u,
                           fill="#57463a")

    def draw_rod(self):
        if self.bobber is None:
            return
        cv = self.cv
        ax = self.pet_x + 5.0 * self.s
        ay = self.ground - 4.5 * self.s
        bx, by = self.bobber
        cx = (ax + bx) / 2
        cy = (ay + by) / 2 + 9 * self.u
        points = []
        for i in range(13):
            k = i / 12
            # quadratic bezier for a light, natural sag
            x = (1 - k) ** 2 * ax + 2 * (1 - k) * k * cx + k * k * bx
            y = (1 - k) ** 2 * ay + 2 * (1 - k) * k * cy + k * k * by
            points.extend((x, y))
        cv.create_line(*points, fill="#aab4c4", width=max(1, int(self.u)),
                       smooth=True)
        # bobber: white body with a red cap
        r = 6 * self.u
        cv.create_oval(bx - r, by - r + 1, bx + r, by + r + 1,
                       fill="#0e1117", outline="")
        cv.create_oval(bx - r, by - r, bx + r, by + r,
                       fill="#F5F7FA", outline="#5a6374")
        cv.create_arc(bx - r, by - r, bx + r, by + r, start=0, extent=180,
                      fill="#F2545B", outline="")
        cv.create_line(bx, by - r - 6 * self.u, bx, by - r,
                       fill="#aab4c4")

    def draw_ripples(self):
        for ripple in self.ripples:
            k = max(0.0, ripple["life"] / ripple["max"])
            self.cv.create_oval(
                ripple["x"] - ripple["r"], ripple["y"] - ripple["r"] * 0.32,
                ripple["x"] + ripple["r"], ripple["y"] + ripple["r"] * 0.32,
                outline="#8FD3C7", width=1,
            )

    def draw_scene(self):
        cv = self.cv
        cv.create_line(self.ml, self.ground + 1, self.mr, self.ground + 1,
                       fill="#2b3442")
        self.draw_fish()
        self.draw_ripples()
        self.draw_pier()
        frame = 1 if self.state in ("cast", "caught") else 0
        self.draw_clawd(self.pet_x, self.pet_bottom, self.s, frame=frame, look=1)
        self.draw_rod()
        if self.state == "bite" and self.bobber is not None:
            self.chip(self.bobber[0], self.bobber[1] - 42 * self.u,
                      "!", self.f_title, GOLD)

        for floater in self.floaters:
            self.chip(floater["x"], floater["y"], floater["text"],
                      self.f_body, floater["color"])

    def hud_text(self):
        return t("arcade.hud_fishing", time=int(math.ceil(self.left_time)),
                 score=self.score)

    def save_result(self):
        self.report(
            counts={"fish_caught": self.caught},
            best=self.score if self.finished_round and self.score > 0 else None,
        )
