import math
import random
import sys
from pathlib import Path

import pygame


pygame.init()
pygame.display.set_caption("Neon Block Jump")

W, H = 720, 360
screen = pygame.display.set_mode((W, H))
clock = pygame.time.Clock()
FPS = 60

BG = (10, 10, 15)
CYAN = (0, 255, 255)
PINK = (255, 0, 170)
YELLOW = (255, 220, 0)
RED = (255, 50, 80)
PLATFORM_COLORS = [
    (255, 0, 170),
    (255, 170, 0),
    (0, 255, 204),
    (170, 0, 255),
    (0, 170, 255),
]

GROUND_Y = 270
BEST_SCORE_FILE = Path("best_score.txt")
DEATH_FREEZE_FRAMES = FPS


def glow_rect(surf, color, rect, alpha=60, blur=8):
    """Draw a filled glow box then a bright border."""
    glow = pygame.Surface((rect[2] + blur * 2, rect[3] + blur * 2), pygame.SRCALPHA)
    inner = pygame.Rect(blur, blur, rect[2], rect[3])
    pygame.draw.rect(glow, (*color, alpha), inner)
    surf.blit(glow, (rect[0] - blur, rect[1] - blur))
    pygame.draw.rect(surf, color, rect, 2)


def neon_line(surf, color, p1, p2, width=2):
    pygame.draw.line(surf, color, p1, p2, width)


def load_best_score():
    try:
        return int(BEST_SCORE_FILE.read_text().strip() or "0")
    except (FileNotFoundError, OSError, ValueError):
        return 0


def save_best_score(score):
    try:
        BEST_SCORE_FILE.write_text(str(int(score)))
    except OSError:
        pass


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.vx = random.uniform(-3, 3)
        self.vy = random.uniform(-5, -1)
        self.life = random.randint(20, 40)
        self.max_life = self.life
        self.color = color
        self.size = random.randint(3, 6)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.2
        self.life -= 1

    def draw(self, surf):
        alpha = int(255 * max(0, self.life) / self.max_life)
        particle = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
        pygame.draw.rect(
            particle,
            (*self.color, alpha),
            (0, 0, self.size * 2, self.size * 2),
        )
        surf.blit(particle, (int(self.x - self.size), int(self.y - self.size)))

    @property
    def alive(self):
        return self.life > 0


class Player:
    W, H = 30, 30

    def __init__(self):
        self.reset()

    def reset(self):
        self.x = 90.0
        self.y = float(GROUND_Y - self.H)
        self.vy = 0.0
        self.jumps_left = 2
        self.on_ground = False
        self.alive = True
        self.squish = 1.0

    def jump(self):
        if self.jumps_left > 0:
            self.vy = -13.5
            self.jumps_left -= 1
            return True
        return False

    def update(self, platforms):
        self.vy += 0.6
        self.y += self.vy

        self.on_ground = False

        foot = self.y + self.H
        for platform in platforms:
            if (
                self.x + self.W - 4 > platform.x
                and self.x + 4 < platform.x + platform.w
                and foot >= platform.y
                and foot <= platform.y + platform.h + 10
                and self.vy >= 0
            ):
                self.y = platform.y - self.H
                self.vy = 0
                self.on_ground = True
                self.jumps_left = 2
                self.squish = 0.6
                break

        self.squish += (1.0 - self.squish) * 0.25

        if self.y > H + 60:
            self.alive = False

    def draw(self, surf, frame, flash=False):
        px, py = int(self.x), int(self.y)
        pw, ph = self.W, int(self.H * self.squish)
        py_adj = py + (self.H - ph)
        body_color = RED if flash else CYAN

        glow_rect(surf, body_color, (px, py_adj, pw, ph), alpha=50)
        pygame.draw.rect(surf, body_color, (px, py_adj, pw, ph), 2)

        blink = (frame % 180) < 8
        if not blink:
            eye_y = py_adj + 8
            pygame.draw.rect(surf, body_color, (px + 6, eye_y, 5, 5))
            pygame.draw.rect(surf, body_color, (px + 19, eye_y, 5, 5))

        trail_alpha = 30
        for i in range(1, 4):
            trail = pygame.Surface((pw, ph), pygame.SRCALPHA)
            trail.fill((*body_color, trail_alpha))
            surf.blit(trail, (px - i * 8, py_adj))
            trail_alpha -= 8


class Platform:
    SEG_W = 15

    def __init__(self, x, color=None):
        self.w = random.randint(4, 8) * 15
        self.h = random.choice([18, 22, 26])
        self.x = float(x)
        self.y = float(GROUND_Y - self.h + 30)
        self.color = color or random.choice(PLATFORM_COLORS)
        self.segs = self.w // self.SEG_W

    def update(self, speed):
        self.x -= speed

    def draw(self, surf):
        ix, iy = int(self.x), int(self.y)
        glow_rect(surf, self.color, (ix, iy, self.w, self.h), alpha=40)
        pygame.draw.rect(surf, self.color, (ix, iy, self.w, self.h), 2)
        for i in range(1, self.segs):
            sx = ix + i * self.SEG_W
            neon_line(surf, self.color, (sx, iy), (sx, iy + self.h), 1)

    @property
    def off_screen(self):
        return self.x + self.w < -10


STARS = [
    (
        random.randint(0, W),
        random.randint(0, GROUND_Y - 40),
        random.randint(1, 2),
        random.randint(0, 200),
    )
    for _ in range(60)
]


def draw_stars(surf, frame):
    for sx, sy, sr, phase in STARS:
        brightness = int(120 + 100 * math.sin((frame + phase) * 0.04))
        brightness = max(60, min(255, brightness))
        color = (0, brightness, brightness)
        pygame.draw.circle(surf, color, (sx, sy), sr)


def draw_ground(surf, frame):
    pygame.draw.line(surf, PINK, (0, GROUND_Y + 30), (W, GROUND_Y + 30), 2)
    for i in range(1, 5):
        alpha_surf = pygame.Surface((W, 1), pygame.SRCALPHA)
        alpha_surf.fill((*PINK, 40 - i * 7))
        surf.blit(alpha_surf, (0, GROUND_Y + 30 + i * 14))

    for j in range(0, W + 40, 40):
        ox = (j - frame * 1.5) % W
        start = (int(ox), GROUND_Y + 30)
        end = (int(ox + 30), GROUND_Y + 86)
        perspective = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.line(perspective, (*PINK, 35), start, end, 1)
        surf.blit(perspective, (0, 0))


FONT_LG = pygame.font.SysFont("Courier New", 28, bold=True)
FONT_MD = pygame.font.SysFont("Courier New", 18, bold=True)
FONT_SM = pygame.font.SysFont("Courier New", 14)


def draw_hud(surf, score, best, speed):
    sc_surf = FONT_MD.render(f"SCORE  {score:05d}", True, CYAN)
    surf.blit(sc_surf, (14, 10))
    bs_surf = FONT_MD.render(f"BEST   {best:05d}", True, (0, 180, 180))
    surf.blit(bs_surf, (14, 32))
    sp_surf = FONT_SM.render(f"SPEED  {speed:.1f}x", True, YELLOW)
    surf.blit(sp_surf, (14, 54))


def draw_overlay(surf, text, subtext):
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 160))
    surf.blit(dim, (0, 0))
    title = FONT_LG.render(text, True, YELLOW)
    surf.blit(title, (W // 2 - title.get_width() // 2, H // 2 - 50))
    subtitle = FONT_MD.render(subtext, True, CYAN)
    surf.blit(subtitle, (W // 2 - subtitle.get_width() // 2, H // 2 + 4))


class Game:
    def __init__(self):
        self.best = load_best_score()
        self.state = "idle"
        self.death_timer = 0
        self.reset()

    def reset(self):
        self.player = Player()
        self.frame = 0
        self.score = 0
        self.speed = 3.5
        self.particles = []
        self.death_timer = 0

        self.platforms = [Platform(20, color=(0, 255, 204))]
        self.platforms[0].w = 200
        self.platforms[0].segs = self.platforms[0].w // Platform.SEG_W
        self._spawn_platforms(4)

    def _max_safe_gap(self):
        jump_time_frames = (13.5 * 2) / 0.6
        safe_distance = jump_time_frames * self.speed
        return max(95, int(safe_distance - 25))

    def _spawn_platforms(self, count=1):
        for _ in range(count):
            last = self.platforms[-1] if self.platforms else None
            min_gap = 95
            max_gap = min(145, self._max_safe_gap())
            if max_gap < min_gap:
                max_gap = min_gap
            gap = random.randint(min_gap, max_gap)
            start_x = (last.x + last.w + gap) if last else W + 60
            self.platforms.append(Platform(start_x))

    def _emit(self, x, y, color, n=8):
        for _ in range(n):
            self.particles.append(Particle(x, y, color))

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            self._action()
        if event.type == pygame.MOUSEBUTTONDOWN:
            self._action()

    def _action(self):
        if self.state == "playing":
            if self.player.jump():
                self._emit(
                    self.player.x + self.player.W // 2,
                    self.player.y + self.player.H,
                    CYAN,
                )
        elif self.state in ("idle", "dead"):
            self.reset()
            self.state = "playing"

    def update(self):
        for particle in self.particles:
            particle.update()
        self.particles = [particle for particle in self.particles if particle.alive]

        if self.state == "idle":
            return

        if self.state == "dying":
            self.death_timer -= 1
            if self.death_timer <= 0:
                self.state = "dead"
            return

        if self.state != "playing":
            return

        self.frame += 1
        self.score = self.frame // 6
        self.speed = 3.5 + (self.score // 100) * 0.4

        self.player.update(self.platforms)

        if not self.player.alive:
            self._emit(
                self.player.x + self.player.W // 2,
                self.player.y + self.player.H // 2,
                PINK,
                n=14,
            )
            self._emit(
                self.player.x + self.player.W // 2,
                self.player.y + self.player.H // 2,
                YELLOW,
                n=10,
            )
            if self.score > self.best:
                self.best = self.score
                save_best_score(self.best)
            self.state = "dying"
            self.death_timer = DEATH_FREEZE_FRAMES
            return

        for platform in self.platforms:
            platform.update(self.speed)
        self.platforms = [platform for platform in self.platforms if not platform.off_screen]
        while len(self.platforms) < 5:
            self._spawn_platforms()

    def draw(self):
        screen.fill(BG)
        draw_stars(screen, self.frame)
        draw_ground(screen, self.frame)

        for platform in self.platforms:
            platform.draw(screen)

        for particle in self.particles:
            particle.draw(screen)

        flash = self.state == "dying" and (self.death_timer // 5) % 2 == 0
        self.player.draw(screen, self.frame, flash=flash)

        draw_hud(screen, self.score, self.best, self.speed)

        if self.state == "idle":
            draw_overlay(screen, "NEON BLOCK JUMP", "Press SPACE to start")
        elif self.state == "dead":
            draw_overlay(screen, "GAME  OVER", f"SCORE {self.score}  |  SPACE to retry")

        pygame.display.flip()


def main():
    game = Game()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            game.handle_event(event)
        game.update()
        game.draw()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
