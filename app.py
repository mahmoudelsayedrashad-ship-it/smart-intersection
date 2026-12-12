"""المحاكاة + السيرفر. التشغيل:  python app.py"""
import json, random, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import model

PAGE = Path(__file__).with_name("index.html")
lock = threading.Lock()

class Sim:
    def __init__(self):
        self.bad, self.paused, self.speed = False, False, 1
        self.reset()

    def reset(self):
        self.q, self.cars, self.log = model.init(), [], []
        self.t, self.spawn, self.press = 0, 0, False

    def sensors(self):               # حساسات الإسعاف (pure signals)
        here = [c["k"] % 2 for c in self.cars if c["amb"] and c["p"] < 235]
        return 1 in here, 0 in here  # (ambNS, ambEW)

    def ambulance(self, k):          # k: 0 من الغرب، 1 من الشمال
        lane = [c for c in self.cars if c["k"] == k]
        if not any(c["amb"] for c in lane):
            p = min([0] + [c["p"] - 34 for c in lane])
            self.cars.append(dict(k=k, p=p, amb=True))

    def step(self, dt):
        self.t += dt
        self.spawn += dt
        if self.spawn > 1.3:         # عربيات عشوائية (environment)
            self.spawn, k = 0, random.randrange(4)
            lane = [c for c in self.cars if c["k"] == k]
            if len(lane) < 4 and not any(c["p"] < 20 for c in lane):
                self.cars.append(dict(k=k, p=-30, amb=False))
        ns, ew = self.sensors()
        old = self.q["s"]
        self.q, guard = model.update(self.q, ns, ew, self.press, dt)
        self.press = False
        if self.q["s"] != old:
            self.log.insert(0, f"t={self.t:.1f}s  {old} → {self.q['s']}  [{guard}]")
            del self.log[30:]
        L = model.lights(self.q, *self.sensors(), self.bad)
        last = {}
        self.cars.sort(key=lambda c: -c["p"])
        for c in self.cars:
            n = c["p"] + (100 if c["amb"] else 80) * dt
            axis = "NS" if c["k"] % 2 else "EW"
            if L[axis] != "G" and c["p"] <= 146 < n:
                n = 146              # خط الوقوف
            if c["k"] in last:
                n = min(n, last[c["k"]] - 34)
            c["p"] = last[c["k"]] = max(c["p"], n)
        self.cars = [c for c in self.cars if c["p"] < 420]

    def state(self):
        ns, ew = self.sensors()
        L = model.lights(self.q, ns, ew, self.bad)
        alarm = ("Collision risk: both directions are open" if model.unsafe(self.q, L)
                 else "Unsafe design is on. Send an ambulance." if self.bad else "")
        return dict(q=self.q, cars=self.cars, t=self.t, L=L, ns=ns, ew=ew,
                    log=self.log, alarm=alarm, bad=self.bad,
                    paused=self.paused, speed=self.speed)

    def command(self, name):
        if name == "ns": self.ambulance(1)
        elif name == "ew": self.ambulance(0)
        elif name == "both": self.ambulance(1); self.ambulance(0)
        elif name == "ped": self.press = True
        elif name == "pause": self.paused = not self.paused
        elif name == "speed": self.speed = 1 if self.speed == 4 else self.speed * 2
        elif name == "bad": self.bad = not self.bad
        elif name == "reset": self.reset()

sim = Sim()

def run():
    prev = time.time()
    while True:
        time.sleep(0.03)
        now = time.time()
        dt, prev = min(now - prev, 0.1), now
        with lock:
            if not sim.paused:
                for _ in range(sim.speed):
                    sim.step(dt)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        kind = "application/json"
        with lock:
            if url.path == "/":
                body, kind = PAGE.read_text(encoding="utf-8"), "text/html"
            elif url.path == "/state":
                body = json.dumps(sim.state())
            elif url.path == "/cmd":
                sim.command(url.query)
                body = json.dumps(sim.state())
            elif url.path == "/check":
                body = json.dumps(model.check(sim.bad))
            else:
                self.send_error(404)
                return
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    threading.Thread(target=run, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("افتح: http://127.0.0.1:8000   (للإيقاف Ctrl+C)")
    webbrowser.open("http://127.0.0.1:8000")
    server.serve_forever()
