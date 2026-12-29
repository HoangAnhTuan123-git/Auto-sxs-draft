"""Plays the gatherer against a fake game (no phone, no mouse, about a minute). Run: python test_gather.py"""
import random
import sys
import types
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

import gather as g
import phone as ph


class Clock:
    now = 1000.0

    def install(self):
        g.time = types.SimpleNamespace(time=lambda: self.now, sleep=self.sleep, strftime=lambda f: "test")

    def sleep(self, s):
        self.now += s


class FakeGame:
    """Walking view and big map drawn from the same data, with lost taps and pop-ups."""

    def __init__(self, clock, seed, fight=0, lost=0.05):
        self.clock, self.rng, self.fight, self.lost = clock, random.Random(seed), fight, lost
        self.screen, self.cam, self.picked, self.taps_on_other = "view", (109.0, 100.0), [], 0
        self.regrow = {}
        self.up = {(x, y, k) for k in g.NAMES for x, y in self.rng.sample(g.DATA["spots"][k], 9)}

    def fog(self, x):
        return x < 30

    def paste(self, img, name, x, y):
        p = ph.picture(name)
        h, w = p.shape[:2]
        x, y = int(x - w // 2), int(y - h // 2)
        if 0 <= x and x + w <= ph.W and 0 <= y and y + h <= ph.H:
            img[y:y + h, x:x + w] = p

    def shot(self):
        self.clock.now += 0.05
        for s, t in list(self.regrow.items()):
            if self.clock.now > t:
                self.up.add(s)
                del self.regrow[s]
        img = np.zeros((ph.H, ph.W, 3), np.uint8)
        if self.screen == "view":
            img[:] = (95, 170, 120)
            self.paste(img, "mark_view.png", 455, 1063)
            for x, y, k in self.up:
                u, v = 297 + 80 * (x - self.cam[0]), 661 - 80 * (y - self.cam[1])
                if 60 < u < 520 and 300 < v < 1000:
                    self.paste(img, f"plant_{k}.png", u, v)
        elif self.screen == "map":
            img[:] = (60, 108, 69)
            edge = int(g.X0 + g.CELL * (30 - self.cam[0]))
            if edge > 0:
                img[:, :min(edge, ph.W)] = (35, 34, 35)
            for x, y in g.PORTALS:
                u, v = int(g.X0 + g.CELL * (x - self.cam[0])), int(g.Y0 - g.CELL * (y - self.cam[1]))
                if not self.fog(x) and 10 < u < ph.W - 10 and 80 < v < 1190:
                    img[v - 8:v + 8, u - 8:u + 8] = (230, 170, 30)
            self.paste(img, "mark_map.png", 544, 889)
        return img

    def tap(self, x, y):
        self.clock.now += 0.5
        if self.screen == "other":
            self.taps_on_other += 1
            return
        if self.rng.random() < self.lost:
            return
        near = lambda p: abs(x - p[0]) < 40 and abs(y - p[1]) < 40
        if self.screen == "view":
            if near(ph.MINIMAP):
                self.screen = "map"
                return
            for s in list(self.up):
                if near((297 + 80 * (s[0] - self.cam[0]), 661 - 80 * (s[1] - self.cam[1]))):
                    if self.fight:
                        self.screen = "other"
                        return
                    self.up.remove(s)
                    self.picked.append(s)
                    self.regrow[s] = self.clock.now + self.rng.uniform(240, 420)
        elif near(ph.BACK):
            self.screen = "view"
        else:
            for px, py in g.PORTALS:
                u, v = g.X0 + g.CELL * (px - self.cam[0]), g.Y0 - g.CELL * (py - self.cam[1])
                if not self.fog(px) and abs(x - u) < 12 and abs(y - v) < 12:
                    self.screen = "other"       # tapping an icon opens a pop-up
                    return
            self.cam = (self.cam[0] + (x - g.X0) / g.CELL, self.cam[1] - (y - g.Y0) / g.CELL)


def no_key():
    pass


def f8_held():
    raise ph.Stop("F8")


def play(case):
    """Runs one game; returns plain numbers so that games can run in separate processes."""
    minutes, seed, fight, key = case
    cv2.setNumThreads(1)          # four games run side by side
    g.print = lambda *a: None
    ph.check_stop_key = f8_held if key else no_key
    clock = Clock()
    clock.install()
    game = FakeGame(clock, seed, fight)
    bot = g.Gatherer(game, list(g.NAMES), minutes, False)
    bot.save = lambda name, img: None
    why = None
    try:
        bot.go()
    except ph.Stop as x:
        why = str(x)
    return len(game.picked), bot.got, game.taps_on_other, why


def main():
    with ProcessPoolExecutor(4) as pool:
        a, b, fight, f8 = pool.map(play, [(20, 1, 0, 0), (20, 2, 0, 0), (20, 3, 1, 0), (5, 4, 0, 1)])
    results = []
    for n, (picked, got, other, why) in enumerate((a, b), 1):
        results += [
            (f"20 phút giả lập, lần {n}: nhặt {picked}, dừng: {why}", why is None and picked >= 8),
            (f"  đếm đúng và không vượt giới hạn ngày: {got}", sum(got.values()) == picked and all(got[k] <= g.DAILY[k] for k in got)),
            ("  không bấm khi có màn hình lạ", other == 0)]
    results += [("gặp trận đánh thì dừng, không bấm gì thêm", fight[3] is not None and fight[2] == 0 and sum(fight[1].values()) == 0),
                ("F8 thì dừng", f8[3] == "F8")]
    for name, ok in results:
        print("OK  " if ok else "LỖI ", name)
    bad = sum(not ok for _, ok in results)
    print("Tất cả đều đạt." if not bad else f"{bad} mục lỗi.")
    return bad


if __name__ == "__main__":
    sys.exit(main())
