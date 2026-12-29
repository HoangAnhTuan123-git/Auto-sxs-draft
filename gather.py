"""Sword x Staff: nhặt khoai tây và Dâu Doo Doo ở Rừng Đại Ngàn (Verdantglade).

Moves only the camera from spot to spot, and taps a plant when it sees one; the game
then walks (or teleports) the character there. Spots under fog are skipped.

  python gather.py --minutes 10      gather both plants
  python gather.py --only potato     potato or berry
  python gather.py --check           look once and report, without tapping anything
  python gather.py --check a.png     the same on a saved picture of the window
  python gather.py --debug           also save pictures of every spot and every pick
Stop: hold F8, or press Ctrl+C.
"""
import argparse
import json
import sys
import time

import cv2
import numpy as np

import phone as ph

NAMES = {"potato": "Khoai tây", "berry": "Dâu Doo Doo"}
DATA = json.loads((ph.HERE / "verdantglade.json").read_text(encoding="utf-8"))
PORTALS = np.array(DATA["portals"], float)
X0, Y0, CELL = 293.3, 666.2, 15      # big map: camera centre and pixels per square
DAILY = {"potato": 20, "berry": 10}  # the game's daily limits
REGROW = 240                         # seconds before looking at a spot again


def portal_icons(big):
    b, g, r = [big[:, :, i].astype(int) for i in range(3)]
    m = ((b > 170) & (g > 110) & (r < 90)).astype(np.uint8)
    m[:310, 425:] = 0
    m[:240] = 0
    m[1165:] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, _, st, ce = cv2.connectedComponentsWithStats(m)
    return [ce[i] for i in range(1, n) if 10 <= st[i][2] <= 26 and 10 <= st[i][3] <= 26]


def fits(big):
    """Every camera position that explains the portal icons: [(hits, missing, position)]."""
    pts, bright, out = portal_icons(big), big.max(axis=2), {}
    for u, v in pts:
        for port in PORTALS:
            c = np.array([port[0] - (u - X0) / CELL, port[1] + (v - Y0) / CELL])
            at = np.stack([X0 + CELL * (PORTALS[:, 0] - c[0]), Y0 - CELL * (PORTALS[:, 1] - c[1])], 1)
            gap = np.array([min(np.hypot(*(a - p)) for p in pts) for a in at])
            hits = int((gap < 9).sum())
            missing = 0
            for (x, y), d in zip(at, gap):
                # A portal on explored ground inside the clear part of the map has to be visible.
                if d >= 9 and 40 < x < 505 and 330 < y < 1140:
                    x, y = int(x), int(y)
                    missing += np.median(bright[y - 12:y + 13, x - 12:x + 13]) > 62
            key = tuple(np.round(c / 2).astype(int))
            if key not in out or (hits, -missing) > (out[key][0], -out[key][1]):
                out[key] = (hits, int(missing), (float(c[0]), float(c[1])))
    return sorted(out.values(), key=lambda f: (f[1] - f[0], f[1]))


def locate(big, cam):
    """Camera position from the portal icons. cam is the current belief, or None."""
    best = None
    for hits, missing, c in fits(big):
        far = max(abs(c[0] - cam[0]), abs(c[1] - cam[1])) if cam else 99
        if far <= 1.5 or (missing == 0 and (hits >= 3 or (hits == 2 and far <= 16))):
            key = (hits - 2 * missing, -far)
            if best is None or key > best[0]:
                best = (key, c)
    return best[1] if best else cam


def free_point(big, q, reach):
    """Closest point to q (within reach) with no icon under it: icons open pop-ups when tapped."""
    b, g, r = [big[:, :, i].astype(int) for i in range(3)]
    icon = ((b > 150) & (r < 120)) | ((r > 185) & (b < 110)) | (big.min(axis=2) > 205)
    near = cv2.blur(icon.astype(np.float32), (41, 41)) * 41 * 41
    best = None
    for dy in range(-reach, reach + 1, 5):
        for dx in range(-reach, reach + 1, 5):
            u, v = q[0] + dx, q[1] + dy
            if 30 < u < 515 and 320 < v < 1150 and near[v, u] < 8:
                if best is None or dx * dx + dy * dy < best[0]:
                    best = (dx * dx + dy * dy, (u, v))
    return best[1] if best else None


SURE = {"potato": 0.53, "berry": 0.65}   # match needed; other things scored at most 0.44 and 0.34


def plant_match(view, kind):
    """(score, pixel) of the best match for plant_<kind>.png in the uncovered middle of the view."""
    p, x, y = ph.picture(f"plant_{kind}.png"), 95, 340
    _, best, _, m = cv2.minMaxLoc(cv2.matchTemplate(view[y:930, x:480], p, cv2.TM_CCOEFF_NORMED))
    return float(best), (x + m[0] + p.shape[1] // 2, y + m[1] + p.shape[0] // 2)


def find_plant(view, kind):
    score, at = plant_match(view, kind)
    return at if score > SURE[kind] else None


class Gatherer:
    def __init__(self, phone, kinds, minutes, debug):
        self.phone = phone
        self.run = ph.HERE / "runs" / time.strftime("%Y%m%d-%H%M%S")
        self.end, self.debug = time.time() + 60 * minutes, debug
        self.spots = [(x, y, k) for k in kinds for x, y in DATA["spots"][k]]
        self.next_look = {s: 0 for s in self.spots}
        self.fog, self.got, self.cam, self.tiles = set(), {k: 0 for k in kinds}, None, []

    def save(self, name, img):
        self.run.mkdir(parents=True, exist_ok=True)
        ph.write_png(self.run / f"{name}.png", img)

    def need(self, kind, timeout, why):
        """Wait for a screen; stop the run (and keep a picture) if it doesn't come."""
        end = time.time() + timeout
        while True:
            ph.check_stop_key()
            img = self.phone.shot()
            if ph.screen_kind(img) == kind:
                return img
            if time.time() > end:
                self.save("stopped", img)
                raise ph.Stop(f"{why} Ảnh: {self.run / 'stopped.png'}")
            time.sleep(.2)

    def px(self, s):
        return round(X0 + CELL * (s[0] - self.cam[0])), round(Y0 - CELL * (s[1] - self.cam[1]))

    def press(self, at, wanted):
        """Tap a map button; tap again if the tap was lost and the old screen is still there."""
        old = "view" if wanted == "map" else "map"
        for _ in range(3):
            self.need(old, 5, "Có màn hình lạ đang mở nên script không bấm.")
            self.phone.tap(*at)
            stop = time.time() + 2.5
            while time.time() < stop:
                kind = ph.screen_kind(self.phone.shot())
                if kind == wanted:
                    return
                time.sleep(.12)
            if kind != old:
                break
        self.need(wanted, 10, "Không mở được bản đồ lớn." if wanted == "map" else "Không quay lại được màn hình đi bộ.")

    def open_map(self):
        self.press(ph.MINIMAP, "map")
        time.sleep(.45)
        big = self.phone.shot()
        self.cam = locate(big, self.cam)
        return big

    def jump(self, q):
        """Tap the big map at q and go back to the map view, with the camera there."""
        self.phone.tap(*q)
        time.sleep(.3)
        if self.cam:
            self.cam = (self.cam[0] + (q[0] - X0) / CELL, self.cam[1] - (q[1] - Y0) / CELL)
        self.press(ph.BACK, "view")

    def pick(self, s, at):
        self.phone.tap(*at)
        stop = time.time() + 25

        def still_there(v):
            p = find_plant(v, s[2])
            return p and abs(p[0] - at[0]) < 40 and abs(p[1] - at[1]) < 40
        while time.time() < stop:
            time.sleep(.5)
            view = self.need("view", 5, "Có màn hình lạ hiện ra sau khi bấm vào cây (có thể là trận đánh).")
            if not still_there(view):
                time.sleep(1)
                view = self.need("view", 5, "Có màn hình lạ hiện ra sau khi bấm vào cây (có thể là trận đánh).")
                if not still_there(view):
                    if self.debug:
                        self.save(f"got-{s[2]}-{s[0]}-{s[1]}", view)
                    return True
        return False

    def go(self):
        if ph.screen_kind(self.phone.shot()) == "map":
            self.press(ph.BACK, "view")
        self.need("view", 5, "Hãy mở bản đồ Rừng Đại Ngàn trong game trước (màn hình thấy nhân vật đứng trên các ô).")
        # Head for explored land until three portals on one screen settle the position.
        rel, been = np.zeros(2), []
        for _ in range(14):
            big = self.open_map()
            if self.cam:
                break
            been.append(rel.copy())
            b, g, r = [big[:, :, k].astype(int) for k in range(3)]
            land = ((g >= b + 15) & (g >= 60)).astype(np.float32)
            land[:320] = land[1150:] = 0
            land = cv2.blur(land, (401, 401), borderType=cv2.BORDER_CONSTANT)
            options = []
            for u in range(60, 511, 75):
                for v in range(340, 1141, 80):
                    to = rel + ((u - X0) / CELL, -(v - Y0) / CELL)
                    alone = min(np.hypot(*(to - o)) for o in been)
                    q = free_point(big, (u, v), 30)
                    if q and alone > 9:
                        options.append((land[v, u] + min(alone, 25) / 100, q))
            if not options:
                break
            q = max(options)[1]
            self.jump(q)
            rel += ((q[0] - X0) / CELL, -(q[1] - Y0) / CELL)
        if not self.cam:
            raise ph.Stop("Không xác định được vị trí trên bản đồ. Bạn có đang ở Rừng Đại Ngàn không?")
        looked = 0
        while time.time() < self.end:
            if big is None:
                big = self.open_map()
            now = time.time()
            bright = big.max(axis=2)
            on_map = lambda s: 30 < self.px(s)[0] < 515 and 320 < self.px(s)[1] < 1150
            for s in self.spots:
                if s not in self.fog and on_map(s):
                    u, v = self.px(s)
                    if np.median(bright[v - 5:v + 6, u - 5:u + 6]) <= 62:
                        self.fog.add(s)
            todo = [s for s in self.spots if s not in self.fog and self.next_look[s] <= now
                    and self.got[s[2]] < DAILY[s[2]]]
            if not todo:
                if all(self.got[k] >= DAILY[k] for k in self.got):
                    print("Đã đủ số lần nhặt trong ngày.")
                    break
                time.sleep(2)
                ph.check_stop_key()
                continue
            s = min(todo, key=lambda s: abs(s[0] - self.cam[0]) + abs(s[1] - self.cam[1]))
            if not on_map(s):
                dx, dy = s[0] - self.cam[0], s[1] - self.cam[1]
                q = (round(X0 + CELL * max(-14, min(14, dx))), round(Y0 - CELL * max(-28, min(20, dy))))
                q = free_point(big, q, 90)
                if not q:
                    raise ph.Stop("Biểu tượng che hết chỗ bấm trên bản đồ lớn.")
                self.jump(q)
                time.sleep(.3)
                big = None
                continue
            q = free_point(big, self.px(s), 25)
            if not q:                                   # an icon sits on the spot
                self.next_look[s] = now + REGROW
                continue
            self.jump(q)
            time.sleep(.55)
            big, looked = None, looked + 1
            self.next_look[s] = time.time() + REGROW
            view = self.phone.shot()
            at = find_plant(view, s[2])
            if self.debug:
                c = view[545:785, 173:413].copy()
                cv2.putText(c, f"{s[2]} {s[0]},{s[1]} {'YES' if at else ''}", (4, 22), 0, .6, (0, 0, 255), 2)
                self.tiles.append(c)
            if at:
                ok = self.pick(s, at)
                self.got[s[2]] += ok
                print(f"{NAMES[s[2]]} ở ({s[0]},{s[1]}): {'đã nhặt' if ok else 'không nhặt được'} | {self.total()}")
        print(f"Xong. Đã xem {looked} điểm, {len(self.fog)} điểm nằm trong sương mù. {self.total()}")

    def total(self):
        return "Tổng số lần nhặt: " + ", ".join(f"{NAMES[k]} {n}" for k, n in self.got.items())

    def sheet(self):
        if self.tiles:
            t = self.tiles + [np.zeros_like(self.tiles[0])] * (-len(self.tiles) % 7)
            self.save("spots", cv2.vconcat([cv2.hconcat(t[i:i + 7]) for i in range(0, len(t), 7)]))
            print("Đã lưu", self.run / "spots.png")


def check(path):
    """Report what the script understands of the current screen. Never taps."""
    if path == "live":
        phone = ph.Phone()
        img = phone.shot()
        ph.write_png(ph.HERE / "check.png", img)
        print("Cửa sổ (trái, trên, rộng, cao):", phone.rect(phone.hwnd), "| ảnh đã lưu: check.png")
    else:
        img = ph.read_png(path)
        if img.shape[:2] != (ph.H, ph.W):
            img = cv2.resize(img, (ph.W, ph.H), interpolation=cv2.INTER_AREA)
    kind = ph.screen_kind(img)
    print("Màn hình:", {"view": "đi bộ (view)", "map": "bản đồ lớn (map)", "other": "KHÔNG NHẬN RA (other)"}[kind])
    print("Điểm nhận diện màn hình (cần > 0.80):", [(k, n, round(s, 2)) for k, n, s in ph.mark_scores(img)])
    if kind == "map":
        print("Cổng dịch chuyển thấy được:", [tuple(int(v) for v in p) for p in portal_icons(img)])
        print("Vị trí camera:", locate(img, None) or "chưa xác định (cần thấy ít nhất 3 cổng)")
    if kind == "view":
        for k in NAMES:
            score, at = plant_match(img, k)
            print(f"{NAMES[k]}: điểm {score:.2f} (cần > {SURE[k]})" + (f", thấy ở {at}" if score > SURE[k] else ", không thấy"))


def main():
    p = argparse.ArgumentParser(description="Sword x Staff: nhặt khoai tây và Dâu Doo Doo")
    p.add_argument("--minutes", type=float, default=10)
    p.add_argument("--only", choices=list(NAMES))
    p.add_argument("--debug", action="store_true")
    p.add_argument("--check", nargs="?", const="live", metavar="PNG")
    a = p.parse_args()
    g = None
    try:
        if a.check:
            check(a.check)
            return 0
        print("Đang nhặt đồ. Giữ F8 để dừng. Đừng dùng chuột trong lúc chạy.")
        g = Gatherer(ph.Phone(), [a.only] if a.only else list(NAMES), a.minutes, a.debug)
        g.go()
    except ph.Stop as x:
        print("Đã dừng:", x)
        if g:
            print(g.total())
    except KeyboardInterrupt:
        print("Đã dừng: Ctrl+C.")
    if g:
        g.sheet()
    return 0


if __name__ == "__main__":
    sys.exit(main())
