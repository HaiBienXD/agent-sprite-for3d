"""Synthesize original wind, foley and sword effects for the 180-frame duel."""
from argparse import ArgumentParser
from array import array
from math import exp, log10, sin, sqrt, tanh, tau
from pathlib import Path
from random import Random
import sys
import wave

RATE = 48000
FPS = 24
N = RATE * 180 // FPS


def mix():
    rng = Random(318)
    left, right = [0.] * N, [0.] * N

    def place(frame, sound, gain, start=0., end=None):
        # Constant-power pan and a submillisecond arrival difference.
        offset = round((frame - 1) * RATE / FPS)
        step = 0 if end is None else (end-start) / len(sound)
        for i, v in enumerate(sound):
            pan = start + i * step
            delay = int(13 * pan)
            a = offset+i+max(0, delay)
            b = offset+i-min(0, delay)
            if 0 <= a < N:
                left[a] += gain * v * sqrt(1-pan)
            if 0 <= b < N:
                right[b] += gain * v * sqrt(1+pan)

    def air(first, last, gain, low, high, pan=0, end=None, attack=.5):
        # Difference of two low-passes, with a moving spectral center. Turbulence
        # intensifies as a blade accelerates, then rolls off as it flies past.
        count = round((last-first) * RATE / FPS)
        sound = []
        fast = slow = 0.
        for i in range(count):
            u = i / count
            v = u/attack if u < attack else (1-u)/(1-attack)
            cutoff = tau/RATE * (low + (high-low)*v)
            fast += (2*rng.random()-1-fast) * min(.91, cutoff)
            slow += (fast-slow) * cutoff*.25
            sound.append((fast-slow) * .72 * v*v / sqrt(cutoff))
        place(first, sound, gain, pan, end)

    def slam(frame, gain, pan=0, size=1.):
        # Low body resonance with a hard, noisy leading edge.
        sound, low = [], 0.
        for i in range(round(.51 * RATE * size)):
            t = i / (RATE * size)
            low += .039 * (2*rng.random() - 1 - low)
            phase = tau * (46*t + 3.6 * (1-exp(-39*t)))
            body = sin(phase) * exp(-17*t) * (1-exp(-650*t))
            sound.append(.50*body + 1.65*low*exp(-11*t))
        place(frame, sound, gain, pan)
        air(frame, frame+1.9, .54*gain, 500, 3800, pan, attack=.024)

    def steel(frame, gain, pan, length):
        # Non-harmonic flexural modes of two pieces of steel. Each contact
        # excites a different set of partials with different damping.
        sound = [0.] * round(length*RATE)
        for lo, hi, amp, decay in ((435, 940, .11, .064), (970, 2100, .097, .126),
                                   (2200, 3900, .059, .104), (4100, 7800, .039, .055)):
            for _ in range(3):
                freq = rng.uniform(lo, hi)
                damp = decay * rng.uniform(.6, 1.45) * length
                phase = rng.random()*tau
                for i in range(min(len(sound), round(6*RATE*damp))):
                    t = i/RATE
                    sound[i] += amp*exp(-t/damp)*sin(phase+tau*freq*t)*min(1, 1200*t)
        place(frame, sound, gain, pan)
        air(frame, frame+length*6, .28*gain, 2200, 6300, pan, attack=.024)

    # Wind on the summit, cloth movement and the first two blade locks.
    for side in (-.71, .71):
        for first in (-44, 19, 82, 145):
            air(first, first+113, .085, 110, 690, side)
    air(1, 9, .20, 330, 2300, .6, .13)
    slam(6, .42, -.35, .58)
    for f, weight, side in ((17, 1., -.06), (32, .88, .08), (82, 1.23, .0)):
        air(f-9, f+1, .57*weight, 270, 2240, -.62, .18, .73)
        air(f-5, f+.6, .33*weight, 630, 4700, .52, -.16, .62)
        slam(f, weight, side)
        steel(f, weight, side, .82)
        steel(f+.31, .29*weight, -.24, .58)
        air(f+2, f+8, .16, 1200, 5200, .0, .43, .35)

    # Push apart, take off, pass in mid-air and touch down on opposite sides.
    air(33, 47, .28, 90, 1200, 0, -.5)
    slam(46, .61, .06, 1.22)
    air(42, 66, .48, 135, 1500, -.35, .33, .35)
    air(48, 63, .20, 1400, 4800, .34, -.62, .37)
    air(60, 80, .23, 220, 2040, .65, -.21, .65)
    air(83, 98, .52, 130, 1930, -.87, .84, .36)
    air(85, 97, .33, 310, 3050, .83, -.91, .42)
    slam(101, .78, -.29, .92)
    slam(101.7, .54, .53, .76)
    air(99, 107, .25, 180, 1900, .06, .5, .26)

    # Array formation, answering ward, then thirteen trajectories from right to left.
    air(107, 138, .46, 160, 1070, .08, .54, .66)
    for i in range(13):
        pan = (i-6)/8
        begin = 112 + abs(i-6)
        steel(begin+rng.random(), .11, pan, .64)
        air(begin-1, begin+8, .085, 650, 4450, 0, pan)
        hit = 142 + (i*3) % 11
        air(hit-6, hit, .22, 640, 3900, .67, -.33+.19*pan, .58)
    air(125, 144, .39, 120, 2210, -.75, -.26, .62)
    slam(127, .47, .47, 1.22)
    slam(138, .48, -.41, .72)
    for i, gain in enumerate((.79, .56, .65, .51, 1.24)):
        frame = 143+3*i
        slam(frame, gain, -.21, 1.45 if i == 4 else .62)
        steel(frame, gain*.76, -.26+rng.uniform(-.18, .18), .96 if i == 4 else .33)
    air(154, 172, .44, 120, 2900, -.12, -.65, .11)
    slam(165, .42, -.67, .7)
    air(163, 178, .19, 190, 1200, .23, .60, .37)

    # Diffuse reflections from the stone and the slopes, darker on each bounce.
    for channel, other in ((left, right), (right, left)):
        for delay, amount in ((.037, .17), (.073, .103), (.131, .083), (.211, .052)):
            lag = round(RATE * (delay+rng.uniform(-.006, .006)))
            tail = 0.
            for i in range(lag, N):
                tail += .24 * (other[i-lag]-tail)
                channel[i] += tail*amount
    samples = array("h")
    for i, (a, b) in enumerate(zip(left, right)):
        fade = min(1., i/(.04*RATE), (N-1-i)/(.37*RATE))
        for value in (a, b):
            samples.append(round(27700 * tanh(1.26*value) * fade))
    return samples


def write(path):
    samples = mix()
    peak = max(map(abs, samples)) / 32768
    rms = sqrt(sum(s*s for s in samples)/len(samples)) / 32768
    if sys.byteorder == "big":
        samples.byteswap()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out, wave.open(out, "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", "uncompressed"))
        wav.writeframes(samples)
    return f"{N/RATE:.2f} s stereo, peak {20*log10(peak):.2f} dBFS, RMS {20*log10(rms):.2f} dBFS"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path to a new stereo PCM WAV file")
    print(write(parser.parse_args().output))


if __name__ == "__main__":
    main()
