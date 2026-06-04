from __future__ import annotations

import random
import argparse
from dataclasses import dataclass

from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from direct.showbase.ShowBaseGlobal import globalClock
from panda3d.core import (
    AntialiasAttrib,
    CardMaker,
    LineSegs,
    OrthographicLens,
    TextNode,
    TransparencyAttrib,
    Vec3,
    WindowProperties,
)


ARENA_WIDTH = 18.0
ARENA_HEIGHT = 12.0
PLAYER_SPEED = 11.0
SPAWN_INTERVAL = 0.72
COIN_INTERVAL = 1.45


@dataclass
class FallingThing:
    node: object
    radius: float
    velocity: Vec3
    kind: str


class SkyDash(ShowBase):
    def __init__(self) -> None:
        super().__init__()

        self.disable_mouse()
        self.set_background_color(0.035, 0.045, 0.065, 1)
        self.render.set_antialias(AntialiasAttrib.MAuto)

        props = WindowProperties()
        props.set_title("Sky Dash - Panda3D")
        self.win.request_properties(props)

        self.keys = {
            "left": False,
            "right": False,
            "up": False,
            "down": False,
            "restart": False,
        }
        self.score = 0
        self.lives = 3
        self.level_time = 0.0
        self.hazard_timer = 0.0
        self.coin_timer = 0.0
        self.game_over = False
        self.things: list[FallingThing] = []

        self.setup_camera()
        self.setup_world()
        self.setup_input()
        self.taskMgr.add(self.update, "update")

    def setup_camera(self) -> None:
        self.camera.set_pos(0, -20, 0)
        self.camera.look_at(0, 0, 0)
        lens = OrthographicLens()
        lens.set_film_size(ARENA_WIDTH, ARENA_HEIGHT)
        self.cam.node().set_lens(lens)

    def setup_world(self) -> None:
        self.star_root = self.render.attach_new_node("stars")
        for _ in range(90):
            dot = self.make_card(
                f"star-{_}",
                random.uniform(0.025, 0.07),
                random.uniform(0.025, 0.07),
                (0.55, 0.70, 0.95, random.uniform(0.30, 0.75)),
            )
            dot.set_pos(
                random.uniform(-ARENA_WIDTH / 2, ARENA_WIDTH / 2),
                0.25,
                random.uniform(-ARENA_HEIGHT / 2, ARENA_HEIGHT / 2),
            )
            dot.reparent_to(self.star_root)

        self.border = self.make_border()
        self.player = self.make_card("player", 0.9, 0.9, (0.18, 0.85, 0.92, 1))
        self.player.set_pos(0, 0, -4.7)

        self.score_text = OnscreenText(
            text="Score: 0",
            pos=(-1.28, 0.91),
            scale=0.065,
            fg=(0.92, 0.96, 1, 1),
            align=TextNode.ALeft,
            mayChange=True,
        )
        self.lives_text = OnscreenText(
            text="Lives: 3",
            pos=(1.08, 0.91),
            scale=0.065,
            fg=(0.92, 0.96, 1, 1),
            align=TextNode.ALeft,
            mayChange=True,
        )
        self.message_text = OnscreenText(
            text="",
            pos=(0, 0.02),
            scale=0.09,
            fg=(1.0, 0.93, 0.72, 1),
            align=TextNode.ACenter,
            mayChange=True,
        )

    def setup_input(self) -> None:
        bindings = {
            "arrow_left": ("left", True),
            "arrow_left-up": ("left", False),
            "a": ("left", True),
            "a-up": ("left", False),
            "arrow_right": ("right", True),
            "arrow_right-up": ("right", False),
            "d": ("right", True),
            "d-up": ("right", False),
            "arrow_up": ("up", True),
            "arrow_up-up": ("up", False),
            "w": ("up", True),
            "w-up": ("up", False),
            "arrow_down": ("down", True),
            "arrow_down-up": ("down", False),
            "s": ("down", True),
            "s-up": ("down", False),
            "r": ("restart", True),
        }
        for event, (key, value) in bindings.items():
            self.accept(event, self.set_key, [key, value])
        self.accept("escape", self.userExit)

    def set_key(self, key: str, value: bool) -> None:
        self.keys[key] = value

    def make_card(self, name: str, width: float, height: float, color: tuple[float, ...]):
        maker = CardMaker(name)
        maker.set_frame(-width / 2, width / 2, -height / 2, height / 2)
        node = self.render.attach_new_node(maker.generate())
        node.set_p(0)
        node.set_color(*color)
        if len(color) == 4 and color[3] < 1:
            node.set_transparency(TransparencyAttrib.M_alpha)
        return node

    def make_border(self):
        lines = LineSegs("arena-border")
        lines.set_thickness(2)
        lines.set_color(0.28, 0.45, 0.74, 1)
        left = -ARENA_WIDTH / 2
        right = ARENA_WIDTH / 2
        bottom = -ARENA_HEIGHT / 2
        top = ARENA_HEIGHT / 2
        lines.move_to(left, 0, bottom)
        lines.draw_to(right, 0, bottom)
        lines.draw_to(right, 0, top)
        lines.draw_to(left, 0, top)
        lines.draw_to(left, 0, bottom)
        return self.render.attach_new_node(lines.create())

    def spawn_hazard(self) -> None:
        size = random.uniform(0.55, 1.15)
        hazard = self.make_card("meteor", size, size, (0.96, 0.27, 0.20, 1))
        hazard.set_pos(random.uniform(-8.0, 8.0), 0, 6.7)
        drift = random.uniform(-1.2, 1.2)
        speed = random.uniform(3.1, 5.3) + min(self.level_time * 0.045, 3.3)
        self.things.append(FallingThing(hazard, size * 0.48, Vec3(drift, 0, -speed), "hazard"))

    def spawn_coin(self) -> None:
        coin = self.make_card("star-coin", 0.48, 0.48, (1.0, 0.84, 0.22, 1))
        coin.set_pos(random.uniform(-8.2, 8.2), 0, 6.7)
        speed = random.uniform(2.5, 3.8) + min(self.level_time * 0.02, 1.6)
        self.things.append(FallingThing(coin, 0.35, Vec3(0, 0, -speed), "coin"))

    def update(self, task):
        dt = globalClock.get_dt()

        if self.game_over:
            if self.keys["restart"]:
                self.restart_game()
                self.keys["restart"] = False
            return task.cont

        self.level_time += dt
        self.update_player(dt)
        self.update_spawns(dt)
        self.update_falling(dt)
        self.update_hud()
        return task.cont

    def update_player(self, dt: float) -> None:
        direction = Vec3(0, 0, 0)
        if self.keys["left"]:
            direction.x -= 1
        if self.keys["right"]:
            direction.x += 1
        if self.keys["up"]:
            direction.z += 1
        if self.keys["down"]:
            direction.z -= 1
        if direction.length_squared() > 0:
            direction.normalize()

        pos = self.player.get_pos() + direction * PLAYER_SPEED * dt
        pos.x = max(-ARENA_WIDTH / 2 + 0.55, min(ARENA_WIDTH / 2 - 0.55, pos.x))
        pos.z = max(-ARENA_HEIGHT / 2 + 0.55, min(ARENA_HEIGHT / 2 - 0.55, pos.z))
        self.player.set_pos(pos)

    def update_spawns(self, dt: float) -> None:
        self.hazard_timer -= dt
        self.coin_timer -= dt
        if self.hazard_timer <= 0:
            self.spawn_hazard()
            self.hazard_timer = max(0.24, SPAWN_INTERVAL - self.level_time * 0.009)
        if self.coin_timer <= 0:
            self.spawn_coin()
            self.coin_timer = COIN_INTERVAL

    def update_falling(self, dt: float) -> None:
        player_pos = self.player.get_pos()
        remaining = []
        for thing in self.things:
            thing.node.set_pos(thing.node.get_pos() + thing.velocity * dt)
            thing.node.set_r(thing.node.get_r() + (160 if thing.kind == "coin" else 75) * dt)

            if thing.node.get_z() < -7:
                thing.node.remove_node()
                continue

            distance = (thing.node.get_pos() - player_pos).length()
            if distance < thing.radius + 0.45:
                thing.node.remove_node()
                if thing.kind == "coin":
                    self.score += 10
                else:
                    self.lives -= 1
                    self.player.set_color(1.0, 0.62, 0.48, 1)
                    self.taskMgr.doMethodLater(0.12, self.restore_player_color, "restore-player")
                    if self.lives <= 0:
                        self.end_game()
                continue
            remaining.append(thing)
        self.things = remaining

    def restore_player_color(self, task):
        self.player.set_color(0.18, 0.85, 0.92, 1)
        return task.done

    def update_hud(self) -> None:
        self.score_text.setText(f"Score: {self.score}")
        self.lives_text.setText(f"Lives: {self.lives}")

    def end_game(self) -> None:
        self.game_over = True
        self.message_text.setText(f"Game Over\nScore: {self.score}\nPress R to restart")

    def restart_game(self) -> None:
        for thing in self.things:
            thing.node.remove_node()
        self.things.clear()
        self.score = 0
        self.lives = 3
        self.level_time = 0.0
        self.hazard_timer = 0.0
        self.coin_timer = 0.0
        self.game_over = False
        self.player.set_pos(0, 0, -4.7)
        self.player.set_color(0.18, 0.85, 0.92, 1)
        self.message_text.setText("")
        self.update_hud()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Sky Dash.")
    parser.add_argument("--smoke-test", action="store_true", help="Start and exit after one update.")
    args = parser.parse_args()

    game = SkyDash()
    if args.smoke_test:
        game.taskMgr.step()
        game.destroy()
    else:
        game.run()
