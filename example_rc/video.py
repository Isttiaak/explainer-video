#!/usr/bin/env python3
"""RC phase-shift oscillator: find Rf for sustained oscillation and the frequency (worked example).

    VIDEO_LANG=bn VIDEO_ORIENT=landscape VIDEO_CUT=full python video.py schedule | still s03@5 | render | pack
    VIDEO_LANG=bn VIDEO_ORIENT=portrait  VIDEO_CUT=short python video.py ...
Layout: landscape = circuit on the left, working on the right of x=1150; portrait = circuit on top,
working below (y from ~990). Everything is timed from S.m("<key>") = when {key:...} is spoken.
"""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.environ.get("EXPLAINER_ENGINE", ""), os.path.join(HERE, "..", "engine"), os.path.join(HERE, "engine")):
    if _p and os.path.exists(os.path.join(_p, "engine.py")):
        sys.path.insert(0, os.path.abspath(_p)); break
sys.path.insert(0, HERE)
import engine as R  # noqa: E402
import lines as L  # noqa: E402

M, PORT, W, H = R.M, R.PORT, R.W, R.H
E, show, blit, T, TX = R.E, R.show, R.blit, R.T, R.TX
WHITE, MUTED, VIO, GRN, ORG, AMB, BLU, PNK = R.WHITE, R.MUTED, R.VIO, R.GRN, R.ORG, R.AMB, R.BLU, R.PNK
C_TXT, C_MUT, C_AMB, C_GRN, C_PNK, C_VIO, C_ORG, C_BLU = (R.C_TXT, R.C_MUT, R.C_AMB, R.C_GRN, R.C_PNK, R.C_VIO,
                                                          R.C_ORG, R.C_BLU)
PX = R.PX

# On-screen text. Bangla specs: list of lines, each a list of "text" and (M, r"tex") math segments.
# Technical words stay in English on screen (Rf, frequency, virtual ground). "<key>@p" = portrait version.
R.TEXT.update({
    "title": "RC Phase-Shift Oscillator",
    "q1": [["i.   Sustained oscillation-এর জন্য ", (M, r"R_f = \ ?")]],
    "q2": [["ii.  Oscillation frequency ", (M, r"f = \ ?")]],
    "given": r"$R_1 = R_2 = R_3 = 10\ \mathrm{k\Omega},\quad C_1 = C_2 = C_3 = 0.001\ \mu\mathrm{F}$",
    "h_ckt": [["Circuit"]],
    "h_bark": [["Barkhausen criteria"]],
    "h_p1": [["Part i:  ", (M, r"R_f = \ ?")]],
    "h_p2": [["Part ii:  ", (M, r"f = \ ?")]],
    "h_sig": [["লুপে সিগন্যাল"]],
    "h_ans": [["উত্তর"]],
    "amp_ph": [["Amplifier:  ", (M, r"180^\circ")]],
    "rc_ph": [["RC network:  ", (M, r"180^\circ")]],
    "tot_ph": [["মোট  ", (M, r"= 360^\circ")]],
    "at_f": [["ওই frequency-তে RC network"], ["সিগন্যালকে ", (M, "29"), " গুণ ছোট করে"]],
    "vg": [["Inverting input = virtual ground,"], ["তাই ", (M, "R_3"), " = amplifier-এর input resistor"]],
    "lg_vo": [["Op-amp output:  ", (M, "v_o")]],
    "lg_vf": [["ফিরে আসা:  ", (M, r"v_f = -\,v_o/29"), "   (বড় করে দেখানো)"]],
    "lg_vf@p": [["ফিরে আসা:  ", (M, r"v_f = -\,v_o/29")], ["(বড় করে দেখানো)"]],
    "lg_amp": [["Amplifier-এর পরে:  ", (M, r"-29\,v_f")]],
    "same": [[(M, r"= v_o"), "  একই সিগন্যাল"]],
    "prac": [["বাস্তবে ", (M, "R_f"), " একটু বেশি রাখা হয় (যেমন ", (M, r"300\ \mathrm{k\Omega}"), "),"],
             ["যাতে oscillation নিজে থেকে শুরু হয়"]],
    "prac@p": [["বাস্তবে ", (M, "R_f"), " একটু বেশি রাখা হয়"], ["(যেমন ", (M, r"300\ \mathrm{k\Omega}"), "),"],
               ["যাতে oscillation নিজে থেকে শুরু হয়"]],
})
EQ = {
    "beta": r"$\beta = \dfrac{v_f}{v_o} = \dfrac{1}{29}$",
    "e1": r"$A\beta = 1$",
    "e2": r"$|A| = \dfrac{1}{\beta} = 29$",
    "e3": r"$\dfrac{R_f}{R_3} = 29$",
    "e4": r"$R_f = 29 \times 10\ \mathrm{k\Omega} = 290\ \mathrm{k\Omega}$",
    "f1": r"$f = \dfrac{1}{2\pi\sqrt{6}\,RC}$",
    "rv": r"$R = 10\ \mathrm{k\Omega}$",
    "cv": r"$C = 0.001\ \mu\mathrm{F}$",
    "f2a": r"$RC = (10\times10^{3})(0.001\times10^{-6})$",
    "f2b": r"$\quad\ \ = 10^{-5}\ \mathrm{s}$",
    "f3": r"$2\pi\sqrt{6} \approx 15.39$",
    "f4": r"$f = \dfrac{1}{15.39\times10^{-5}\ \mathrm{s}} \approx 6.5\ \mathrm{kHz}$",
    "ans1": r"$R_f = 290\ \mathrm{k\Omega}$",
    "ans2": r"$f \approx 6.5\ \mathrm{kHz}$",
}

# ---------------------------------------------------------------- circuit geometry (local units)
NIN = (90.0, 170.0)
AL, AT, ACY, AHH = 170.0, 330.0, 200.0, 80.0
O = (380.0, 200.0)
CAPX = [455.0, 640.0, 825.0]
NODES = [(560.0, 200.0), (745.0, 200.0), (930.0, 200.0)]
J = (975.0, 200.0)
FBY = 430.0
P_IN = [(AL, ACY - 30), NIN]
P_PLUS = [(AL, ACY + 30), (120.0, ACY + 30), (120.0, 300.0)]
P_RF1 = [NIN, (90.0, 70.0), (200.0, 70.0)]
P_RF2 = [(300.0, 70.0), (380.0, 70.0), O]
P_OUT = [(AT, ACY), O]
P_FB = [J, (975.0, FBY), (90.0, FBY), NIN]
LOOP = [O, (CAPX[0], 200.0), NODES[0], NODES[1], NODES[2], J, (975.0, FBY), (90.0, FBY), NIN, (AL, ACY - 30),
        (AT, ACY), O]
CKT = (10.0, 330.0, 1.0) if PORT else (40.0, 225.0, 1.05)   # (x, y, scale) of the circuit on screen


def draw_circuit(ctx, P, t):
    """P: progress of each part (0..1) plus labels/dot/pulses; glow comes from the narration highlights."""
    g = lambda n: P.get(n, 0.0)  # noqa: E731
    hl = R.hl
    W8 = 0.85
    R.wire(ctx, P_IN, WHITE, g("w_in"), W8, arrow=False, glow=hl("fb"), gcol=PNK)
    R.wire(ctx, P_PLUS, WHITE, g("w_in"), W8, arrow=False)
    if g("w_in") > 0.98:
        R.ground(ctx, 120, 300, 1)
    rfg = max(hl("rf"), hl("e3"), hl("e4"), hl("ans1"), hl("prac"))
    R.wire(ctx, P_RF1, WHITE, g("rf"), W8, arrow=False)
    R.resistor(ctx, (200, 70), (300, 70), WHITE, 1, E(g("rf"), 0.3, 0.8), rfg)
    R.wire(ctx, P_RF2, WHITE, E(g("rf"), 0.6, 1.0), W8, arrow=False)
    R.wire(ctx, P_OUT, WHITE, g("amp"), W8, arrow=False, glow=hl("w_amp") * 0.8, gcol=GRN)
    R.opamp(ctx, AL, AT, ACY, AHH, g("amp"), max(hl("amp"), hl("ph_amp"), hl("w_amp")))
    pc = g("rc")
    if pc > 0.002:
        segs = [(O, (CAPX[0], 200)), ((CAPX[0] + 12, 200), (CAPX[1], 200)), ((CAPX[1] + 12, 200), (CAPX[2], 200)),
                ((CAPX[2] + 12, 200), J)]
        for i, (a, b) in enumerate(segs):
            R.wire(ctx, [a, b], WHITE, E(pc, i * 0.2, i * 0.2 + 0.25), W8, arrow=False)
        capg = max(hl("cap"), hl("rc"), hl("cv"), hl("ph_rc"), hl("att"))
        resg = max(hl("res"), hl("rc"), hl("rv"), hl("ph_rc"), hl("att"))
        for i in range(3):
            a = E(pc, 0.12 + i * 0.2, 0.3 + i * 0.2)
            R.capacitor(ctx, CAPX[i], 200, ORG, a, capg)
            x = NODES[i][0]
            if a > 0.01:
                R.dot(ctx, NODES[i], 5, WHITE, a)
                R.line(ctx, (x, 200), (x, 235), WHITE, 3, W8 * a)
                rg = max(resg, hl("r3") if i == 2 else 0, hl("e3") if i == 2 else 0)
                R.resistor(ctx, (x, 235), (x, 315), BLU, a, 1.0, rg)
                R.line(ctx, (x, 315), (x, 335), WHITE, 3, W8 * a)
                R.ground(ctx, x, 335, a)
                blit(ctx, T(r"$C_%d$" % (i + 1), 28, C_ORG), CAPX[i] + 6, 166, a, "cb")
                blit(ctx, T(r"$R_%d$" % (i + 1), 28, C_BLU), x - 22, 275, a, "rm")
    R.wire(ctx, P_FB, WHITE, g("fb"), W8, arrow=True, glow=max(hl("fb"), hl("w_vf") * 0.7), gcol=PNK)
    if g("fb") > 0.02:
        R.dot(ctx, J, 5, WHITE, 1); R.dot(ctx, NIN, 5, WHITE, E(g("fb"), 0.95, 1))
    if g("w_in") > 0.5:
        R.dot(ctx, O, 5, WHITE, 1)
    # labels: Rf turns into "Rf = 290 kΩ" once it is found
    rf_lab = g("rf_lab")
    if g("rf") > 0.5:
        blit(ctx, T(r"$R_f$", 28, C_TXT), 250, 42, E(g("rf"), 0.6, 1.0) * (1 - rf_lab), "cb")
        if rf_lab > 0.01:
            blit(ctx, T(r"$R_f = 290\ \mathrm{k\Omega}$", 28, C_AMB), 250, 42, rf_lab, "cb")
    for key, pos, txt, col in (("lab_vo", (O[0] + 8, 146), r"$v_o$", C_GRN), ("lab_vf", (J[0] + 14, 168), r"$v_f$", C_PNK)):
        if g(key) > 0.01:
            blit(ctx, T(txt, 30, col), pos[0], pos[1], g(key), "lb")
    # phase badges
    a = g("b_amp")
    if a > 0.01:
        s = T(r"$180^\circ$", 32, C_VIO)
        R.hlbox(ctx, s, 250, 312, "cm", hl("ph_amp") * a, pad=8)
        blit(ctx, s, 250, 312, a, "cm")
    a = g("b_rc")
    if a > 0.01:
        R.stroke_pts(ctx, [(440, 132), (440, 118), (955, 118), (955, 132)], ORG, 2.5, 0.8 * a)
        s = T(r"$180^\circ$", 32, C_ORG)
        R.hlbox(ctx, s, 698, 100, "cb", hl("ph_rc") * a, pad=8)
        blit(ctx, s, 698, 100, a, "cb")
    # a signal dot travelling round the loop, and pulsing nodes
    if P.get("dot") is not None:
        p, _ = R.poly_partial(LOOP, P["dot"])
        da = P.get("dot_a", 1)
        R.dot(ctx, p[-1], 22, AMB, 0.25 * da); R.dot(ctx, p[-1], 10, R.lighten(AMB, 0.4), da)
    for key, pos, col in (("pulse_o", O, GRN), ("pulse_j", J, PNK), ("pulse_a", (AT, ACY), GRN)):
        h = P.get(key, 0)
        if h > 0.01:
            ph = 0.5 + 0.5 * math.sin(t * 6)
            R.dot(ctx, pos, 16 + 8 * ph, col, 0.25 * h); R.dot(ctx, pos, 8, R.lighten(col, 0.4), h)


def given_line(ctx, alpha):
    gv = T(R.TEXT["given"], 24 if PORT else 26, C_MUT)
    gx, gy = (W / 2, 830) if PORT else (CKT[0] + 545 * CKT[2], 745)
    blit(ctx, gv, gx, gy, alpha, "cm")


def full_ckt():
    return dict(w_in=1, rf=1, amp=1, rc=1, fb=1)


def circuit(ctx, P, t):
    R.at(ctx, CKT, lambda: draw_circuit(ctx, P, t))


def travel_dot(P, t, t0, t1):
    if t0 - 0.2 < t < t1 + 0.6:
        P["dot"] = R.clamp((t - t0) / max(0.1, t1 - t0)); P["dot_a"] = E(t, t0 - 0.2, t0) * (1 - E(t, t1, t1 + 0.5))


# ---------------------------------------------------------------- scenes: fn(ctx, t, S), t = seconds into the scene
def s01(ctx, t, S):
    R.bg(ctx)
    k = R.scene_out(t, S.dur, 0.6)
    ty, y1, y2, yg, qx = (620, 860, 980, 1120, 70) if PORT else (320, 520, 620, 760, 330)
    show(ctx, T(R.TEXT["title"], 46 if PORT else 64, C_AMB), W / 2, ty, t, 0.25, anchor="cm", key="osc", alpha=k)
    show(ctx, TX("q1", 34), qx, y1, t, min(S.c("s01_c02") - 0.2, 1.2), anchor="lm", key="q1", alpha=k)
    show(ctx, TX("q2", 34), qx, y2, t, S.c("s01_c03") - 0.2, anchor="lm", key="q2", alpha=k)
    show(ctx, T(R.TEXT["given"], 24 if PORT else 28, C_MUT), W / 2, yg, t, 0.8, anchor="cm", alpha=k)


def s02(ctx, t, S):
    R.bg(ctx)
    R.heading(ctx, "h_ckt", t, S.dur, out=False)
    P = {}
    ta = min(S.m("amp"), S.c("s02_c01") + 2.5) - 0.3
    P["amp"] = E(t, ta, ta + 0.7); P["w_in"] = E(t, ta + 0.3, ta + 0.9)
    tr = S.m("rf") - 0.3
    P["rf"] = E(t, tr, tr + 1.0)
    tc = S.m("rc") - 0.3
    P["rc"] = E(t, tc, tc + 2.2)
    tf = S.m("fb") - 0.2
    P["fb"] = E(t, tf, tf + 1.3)
    travel_dot(P, t, S.me("fb") + 0.3, S.ce("s02_c04") + 0.4)
    circuit(ctx, P, t)
    given_line(ctx, E(t, S.m("res") + 0.3, S.m("res") + 0.8))


def s03(ctx, t, S):
    R.bg(ctx, 1)
    R.heading(ctx, "h_bark", t, S.dur)
    k = R.scene_out(t, S.dur, 0.5)
    P = full_ckt()
    P["b_amp"] = E(t, S.m("ph_amp") - 0.2, S.m("ph_amp") + 0.3) * k
    P["b_rc"] = E(t, S.m("ph_rc") - 0.2, S.m("ph_rc") + 0.3) * k
    P["lab_vo"] = P["lab_vf"] = E(t, S.m("att") - 0.3, S.m("att") + 0.2) * k
    circuit(ctx, P, t)
    given_line(ctx, 1.0)
    ys = [1000 + 82 * i for i in range(8)] if PORT else [320 + 82 * i for i in range(8)]
    show(ctx, TX("amp_ph", 32), PX, ys[0], t, S.m("ph_amp") - 0.2, anchor="lm", key="ph_amp", alpha=k)
    show(ctx, TX("rc_ph", 32), PX, ys[1], t, S.m("ph_rc") - 0.2, anchor="lm", key="ph_rc", alpha=k)
    show(ctx, TX("tot_ph", 34, C_AMB), PX, ys[2], t, S.m("ph_tot") - 0.2, anchor="lm", key="ph_tot", alpha=k)
    a = E(t, S.m("att") - 0.5, S.m("att")) * k
    R.line(ctx, (PX, ys[2] + 48), (PX + (880 if PORT else 640), ys[2] + 48), WHITE, 1.5, 0.25 * a)
    show(ctx, TX("at_f", 26, C_TXT), PX, ys[3] + (40 if PORT else 30), t, S.m("att") - 0.2, anchor="lm", key="att",
         alpha=k)
    show(ctx, T(EQ["beta"], 38, C_AMB), PX, ys[5] + (40 if PORT else 10), t, S.m("beta") - 0.3, anchor="lm",
         key="beta", alpha=k)


def s04(ctx, t, S):
    R.bg(ctx, 1)
    R.heading(ctx, "h_p1", t, S.dur)
    k = R.scene_out(t, S.dur, 0.5)
    P = full_ckt()
    P["rf_lab"] = E(t, S.me("e4") + 0.2, S.me("e4") + 0.8)
    circuit(ctx, P, t)
    given_line(ctx, 1.0)
    ys = [990, 1090, 1220, 1360, 1500] if PORT else [320, 420, 540, 680, 820]
    show(ctx, T(EQ["e1"], 38), PX, ys[0], t, S.m("e1") - 0.3, anchor="lm", key="e1", alpha=k)
    show(ctx, T(EQ["e2"], 38), PX, ys[1], t, S.m("e2") - 0.3, anchor="lm", key="e2", alpha=k)
    show(ctx, TX("vg", 26, C_MUT), PX, ys[2], t, S.c("s04_c03") + 0.2, anchor="lm", key="r3", alpha=k)
    show(ctx, T(EQ["e3"], 38), PX, ys[3], t, S.m("e3") - 0.3, anchor="lm", key="e3", alpha=k)
    R.answer_box(ctx, T(EQ["e4"], 34, C_AMB), PX, ys[4], t, S.m("e4") - 0.3, alpha=k, key="e4")


def s05(ctx, t, S):
    R.bg(ctx, 1)
    R.heading(ctx, "h_p2", t, S.dur)
    k = R.scene_out(t, S.dur, 0.6)
    P = full_ckt(); P["rf_lab"] = 1
    circuit(ctx, P, t)
    given_line(ctx, 1.0)
    ys = [1000, 1120, 1215, 1290, 1390, 1530] if PORT else [330, 450, 545, 615, 700, 840]
    show(ctx, T(EQ["f1"], 38), PX, ys[0], t, S.m("f1") - 0.3, anchor="lm", key="f1", alpha=k)
    show(ctx, T(EQ["rv"], 32, C_BLU), PX, ys[1], t, S.m("rv") - 0.2, anchor="lm", key="rv", alpha=k)
    show(ctx, T(EQ["cv"], 32, C_ORG), PX + (360 if PORT else 300), ys[1], t, S.m("cv") - 0.2, anchor="lm", key="cv",
         alpha=k)
    show(ctx, T(EQ["f2a"], 28), PX, ys[2], t, S.m("f2") - 0.3, anchor="lm", key="f2", alpha=k)
    show(ctx, T(EQ["f2b"], 28), PX, ys[3], t, S.m("f2") + 0.4, anchor="lm", alpha=k)
    show(ctx, T(EQ["f3"], 32), PX, ys[4], t, S.m("f3") - 0.3, anchor="lm", key="f3", alpha=k)
    R.answer_box(ctx, T(EQ["f4"], 34, C_AMB), PX, ys[5], t, S.m("f4") - 0.3, alpha=k, key="f4")


def s06(ctx, t, S):
    R.bg(ctx, 1)
    R.heading(ctx, "h_sig", t, S.dur)
    k = R.scene_out(t, S.dur, 0.6)
    P = full_ckt(); P["rf_lab"] = 1
    travel_dot(P, t, S.c("s06_c01") + 0.6, S.ce("s06_c01") + 0.8)
    P["pulse_o"] = R.hl("w_vo"); P["pulse_j"] = R.hl("w_vf"); P["pulse_a"] = R.hl("w_amp")
    P["lab_vo"] = E(t, S.m("w_vo") - 0.3, S.m("w_vo")) * k
    P["lab_vf"] = E(t, S.m("w_vf") - 0.3, S.m("w_vf")) * k
    circuit(ctx, P, t)
    given_line(ctx, 1.0)
    x0, x1, yr, amp, lab_dy = (90, 990, [990, 1240, 1490], 60, 100) if PORT else (1200, 1840, [380, 600, 820], 52, 92)
    move = t * 2.0
    for i, (key, lk) in enumerate((("w_vo", "lg_vo"), ("w_vf", "lg_vf"), ("w_amp", "lg_amp"))):
        tA = S.m(key) - 0.2
        a = E(t, tA, tA + 0.5) * k
        if a <= 0.01:
            continue
        yc = yr[i]
        R.hlbox(ctx, TX(lk, 24), x0, yc - lab_dy, "lm", R.hl(key) * a, pad=8)
        blit(ctx, TX(lk, 24, C_TXT), x0, yc - lab_dy, a, "lm")
        R.line(ctx, (x0, yc), (x1, yc), WHITE, 1, 0.18 * a)
        u1 = E(t, tA, tA + 1.6)
        if i == 0:
            R.stroke_pts(ctx, R.sine(x0, x1, yc, amp, ph=-move, u1=u1), GRN, 3.5, a)
            continue
        ctx.save(); ctx.set_dash([8, 8])
        R.stroke_pts(ctx, R.sine(x0, x1, yc, amp, ph=-move), MUTED, 1.5, 0.45 * a)   # v_o for reference
        ctx.restore()
        if i == 1:   # v_f = -v_o/29, drawn enlarged so it is visible
            R.stroke_pts(ctx, R.sine(x0, x1, yc, amp * 0.35, ph=-move + math.pi, u1=u1), PNK, 3.5, a)
        else:
            R.stroke_pts(ctx, R.sine(x0, x1, yc, amp, ph=-move, u1=u1), GRN, 3.5, a)
            sa = E(t, S.m("w_same") - 0.2, S.m("w_same") + 0.3) * k
            if sa > 0.01:
                s = TX("same", 28, C_GRN)
                R.hlbox(ctx, s, x1, yc + amp + 34, "rm", R.hl("w_same") * sa, pad=8)
                blit(ctx, s, x1, yc + amp + 34, sa, "rm")


def s07(ctx, t, S):
    R.bg(ctx, 1)
    R.heading(ctx, "h_ans", t, S.dur, out=False)
    k = R.scene_out(t, S.dur, 0.9)
    P = full_ckt(); P["rf_lab"] = 1
    circuit(ctx, P, t)
    given_line(ctx, 1.0)
    if PORT:
        py, bx, by, bw, bh, y1, y2 = 980, 60, 1180, 960, 380, 1290, 1440
    else:
        py, bx, by, bw, bh, y1, y2 = 340, 1180, 500, 680, 360, 610, 770
    show(ctx, TX("prac", 26, C_TXT), PX, py, t, S.c("s07_c01") + 0.4, anchor="lm", key="prac", alpha=k)
    tb = S.c("s07_c02") - 0.1
    R.box(ctx, bx, by, bw, bh, AMB, 0.8 * E(t, tb, tb + 0.5) * k, E(t, tb, tb + 1.0), fill=0.05)
    show(ctx, T(EQ["ans1"], 50, C_AMB), bx + bw / 2, y1, t, S.m("ans1") - 0.2, anchor="cm", key="ans1", alpha=k)
    show(ctx, T(EQ["ans2"], 50, C_AMB), bx + bw / 2, y2, t, S.m("ans2") - 0.2, anchor="cm", key="ans2", alpha=k)


def thumb(ctx):
    """YouTube thumbnail (drawn at 1920x1080, saved 1280x720)."""
    R.bg(ctx)
    R.HL.update({"rc": 0.8})
    R.at(ctx, (40, 330, 1.05), lambda: draw_circuit(ctx, dict(full_ckt(), rf_lab=1), 0))
    blit(ctx, T("RC Phase-Shift Oscillator", 80, C_TXT), W / 2, 150, 1, "cm")
    eq = T(r"$f = \dfrac{1}{2\pi\sqrt{6}\,RC}$", 70, C_AMB)
    R.box(ctx, 1440 - eq.get_width() / 2 - 40, 620 - eq.get_height() / 2 - 30, eq.get_width() + 80,
          eq.get_height() + 60, AMB, 1.0, 1.0, fill=0.12, lw=5, r=24)
    blit(ctx, eq, 1440, 620, 1, "cm")
    blit(ctx, R.BN([["ধাপে ধাপে সমাধান:  ", (M, r"R_f = 290\ \mathrm{k\Omega},\ \ f \approx 6.5\ \mathrm{kHz}")]],
                   40, C_MUT), W / 2, 975, 1, "cm")


if __name__ == "__main__":
    R.run({"s01": s01, "s02": s02, "s03": s03, "s04": s04, "s05": s05, "s06": s06, "s07": s07}, L,
          EXTRA={"s02_c04": 0.6, "s04_c05": 0.5, "s05_c05": 0.5, "s06_c05": 0.6},   # extra pause after a clip
          SCENE_TAIL={"s07": 1.4},                                                    # extra hold at a scene end
          SHORT_DROP={"bn": []},          # clip ids to leave out of the Short if it runs past 2:58
          THUMB=thumb)
