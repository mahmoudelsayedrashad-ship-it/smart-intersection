"""النموذج الرياضي: Extended FSM + Timed Automaton"""
from collections import deque

def init():                      # initialState
    return dict(s="RED", d="NS", x=0, ped=False)

def update(q, ns, ew, btn, dt):
    """(state, inputs) -> (next state, guard اللي اتحقق)"""
    s, d, x, ped = q["s"], q["d"], q["x"] + dt, q["ped"]
    if btn and s != "WALK":
        ped = True
    o = "EW" if d == "NS" else "NS"          # الاتجاه التاني
    amb = {"NS": ns, "EW": ew}
    nxt, guard = None, ""
    if s.endswith("_G"):
        if not amb[d] and (amb[o] or x >= 15):
            nxt, guard = d + "_Y", "amb_o and not amb_d" if amb[o] else "x >= 15"
    elif s.endswith("_Y"):
        if x >= 3:
            nxt, guard, d = "RED", "x >= 3", o
    elif s == "WALK":
        if x >= 8:
            nxt, guard = "RED", "x >= 8"
    elif x >= 2:                              # RED
        if ns:                                # أولوية NS تحافظ على الـ determinism
            nxt, guard, d = "NS_G", "ambNS", "NS"
        elif ew:
            nxt, guard, d = "EW_G", "not ambNS and ambEW", "EW"
        elif ped:
            nxt, guard, ped = "WALK", "ped", False
        else:
            nxt, guard = d + "_G", "x >= 2"
    if nxt:
        s, x = nxt, 0
    return dict(s=s, d=d, x=x, ped=ped), guard

def lights(q, ns, ew, bad=False):
    L = {"NS": "R", "EW": "R"}
    if q["s"].endswith(("_G", "_Y")):
        L[q["d"]] = q["s"][-1]
    if bad:                       # التصميم الغلط: الحساس بيفتح الإشارة من غير تنسيق
        if ns: L["NS"] = "G"
        if ew: L["EW"] = "G"
    return L

def unsafe(q, L):
    green = [v != "R" for v in L.values()]
    return all(green) or (q["s"] == "WALK" and any(green))

def check(bad=False):
    """Reachability analysis (BFS) بخطوة 1 ثانية"""
    key = lambda q: (q["s"], q["d"], q["x"], q["ped"])
    queue = deque([(init(), ["RED"])])
    seen, edges = {key(init())}, 0
    while queue:
        q, path = queue.popleft()
        for m in range(8):                    # كل احتمالات المدخلات
            ns, ew, btn = bool(m & 1), bool(m & 2), bool(m & 4)
            n, _ = update(q, ns, ew, btn, 1)
            n["x"] = min(n["x"], 15)
            edges += 1
            p = path if n["s"] == q["s"] else path + [n["s"]]
            if unsafe(n, lights(n, ns, ew, bad)):
                return f"Unsafe. Counterexample: {' → '.join(p)} with ambNS={int(ns)}, ambEW={int(ew)}"
            if key(n) not in seen:
                seen.add(key(n))
                queue.append((n, p))
    return f"Safe. {len(seen)} states and {edges} transitions checked, no unsafe state."
