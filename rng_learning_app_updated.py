"""
Interactive RNG / NIST-style learning app
-----------------------------------------
Requirements:
    pip install pillow

Uses only:
    tkinter, tkinter.messagebox, PIL (Pillow), plus Python standard library.

This is an educational simulator. Its compact tests are inspired by concepts in
NIST SP 800-22; it is NOT a validated implementation of the complete NIST STS.
Run with: python rng_learning_app.py
"""

import tkinter as tk
from tkinter import messagebox, filedialog
from PIL import Image, ImageTk, ImageDraw
import random
import math
import time
import threading
import secrets
from pathlib import Path

from nist_tests import run_test, format_result


# ----------------------------- Test material -----------------------------

MANDATORY_TESTS = [
    {
        "name": "Frequency (Monobit) Test",
        "short": "Checks whether the numbers of 0s and 1s are approximately balanced.",
        "detail": (
            "This test identifies the number of zeros and the number of ones in a given bitstream. "
            "A non-random number will not have roughly the same number of zeros and ones."
        ),
        "metric": "ones",
    },
    {
        "name": "Runs Test",
        "short": "Checks the number of uninterrupted runs of identical bits.",
        "detail": (
            "This test counts the instances of consecutive ones (one runs) and consecutive zeros (zero runs) "
            "A non-random number will have a bitstream that is oscillating (switching values) too quickly "
            "Graph the number of runs per each run length and calculate graph’s p-value.  A random result requires a p-value over 0.01 "
        ),
        "metric": "runs",
    },
    {
        "name": "Discrete Fourier Transform Spectral Test",
        "short": "Looks for repetitive patterns.",
        "detail": (
            "This test detects repetitive patterns by converting bitstream to frequency graph. "
            "A non-random result will have patterns of bits that repeat regularly which creates spikes in the graph. "
            "This test transforms bitstream to a string of -1s and 1s, performs a DFT on that string of data, "
            "then uses P-values to determine how unusual the DFT’s magnitudes are since patterns "
            "occurring at regular intervals will appear as peaks in DFT spectrum"),
        "metric": "DFT",
    },
    {
        "name": "Linear Complexity Test",
        "short": "Determines the length of the LFSR required to generate the PRNG.",
        "detail": (
            "This tests determine the length of an LFSR required to characterize a random number. "
            "A non-random result will have an LFSR that is too short which implies high-level repetition in the bitstream. "
        ),
        "metric": "LFSR",
    },
    {
        "name": "Serial Test",
        "short": "Looks at the distribution of short bit patterns.",
        "detail": (
            "This test determines the frequency of all possible overlapping patterns. Patterns are short strings of numbers such as 000, 001, 101, etc. "
            "There are expected to be reoccurring patterns, especially of short bit lengths, "
            "but they should occur at expected frequencies (checked using P-values). This test "
            "directly counts patterns (unlike the DFT test). A non-random result should have sufficiently large p-values."
        ),
        "metric": "patterns",
    },
]

OPTIONAL_TESTS = [
    {
        "name": "Random Binary Matrix",
        "short": "Determines dependencies amoung bit substrings.",
        "detail": (
            "This test determines if there are dependencies between bit substrings because "
            "a non-random number will have linear dependencies between fixed length substrings. "
            "Substrings of the random number are used to assemble a matrix, and the bottom rows of the "
            "resulting matrix must not be dependent on the rows above them."),
        "metric": "matrix",
    },
    {
        "name": "Overlapping/Periodic Template Matching Test",
        "short": "Looks for instances of a specific string.",
        "detail": (
            "This test determines number of potentially overlapping, occurrences of a specific string where overlapping "
            "occurrences means two occurrences of a string can use overlapping bits (e.g. 101 occurs twice in 10101 but the middle 1 is shared). " 
            "The number of expected occurrences is dependent on the pattern length, and "
            "a non-random number must have a statistically expected number of pattern occurrences."
        ),
        "metric": "templates",
    },
    {
        "name": "Maurer’s Universal Statistical Test",
        "short": "Determines if random number is repetative.",
        "detail": (
            "This test analyzed the number of bits between matching patterns to determine if a sequence can be compressed. "
            "It measures how quickly blocks repeat, similar to the serial test but without overlapping windows. "
            "A non-random number will be significantly compressible so can be represented by fewer bits than is currently presented"),
        "metric": "repetitions",
    },
    {
        "name": "Approximate Entropy Test",
        "short": "Determines the entropy of a random number.",
        "detail": (
            "This test determines the frequency of overlapping m-bit patterns and compares them to the frequency of overlapping patterns of adjacent lengths (m+1) "
            "A non-random number will have m-bit and m+1-bit pattern frequency comparisons that fall outside of an expected result"),
        "metric": "Entropy",
    },
    {
        "name": "Cumulative Sum Test",
        "short": "Looks at the distance of walks away from zero in random numbers.",
        "detail": (
            "This test determines the maximum distance from zero a partial sequence gets if 1s add 1 to the walk distance and 0s subtract 1 "
            "e.g. 110001111 will have a maximum walk of 3 (1 + 1 – 1 – 1 – 1 + 1 + 1 + 1 + 1 = 3). "
            "It checks for running excesses of ones or zeros since long runs would increase walk distance since "
            "a non-random number will have a cumulative sum that is not close to zero."),
        "metric": "walk length",
    },
    {
        "name": "Random Excursions Test",
        "short": "Looks at the frequnecy of walk distances in random numbers.",
        "detail": (
            "This test determines the frequency of particular walk levels (cumulative sum results between each sum of zero). "
            "A non-random number will have frequencies of specific walk levels that fall outside the expectations for random numbers."),
        "metric": "walk frequency",
    },
]

PYTHON_CASES = [
    {
        "name": "Markov Chain",
        "explanation_test": "Frequency (Monobit) Test",
        "generator": "A Markov chain is a mathematical matrix model that moves between multiple states as a function of time. Here it is combined with a linear congruential generator (LCG) to generate semi-random transition choice that determine the next state of the Markov chain matrix.",
        "code": """import math

def flawed_bits(n_bits=1_000_000, seed=0):

    if n_bits < 0:
        raise ValueError("Number of bits must be non-negative")

    state = 0
    choice_state = seed & 0xFFFFFFFF

    for _ in range(n_bits):
        #Pseudorandom driver that determines Markov state transitions
        choice_state = (
            1664525 * choice_state + 1013904223
        ) & 0xFFFFFFFF

        if state == 0:
            if choice_state < (1 << 30):
                state = 1
        else:
            if choice_state < (1 << 31):
                state = 0

        yield state


bits = ''.join(map(str, flawed_bits()))
print(bits)
""",
    },


    {
        "name": "32-bit XORShift",
        "explanation_test": "Runs Test",
        "generator": "A 32-bit XORShift shifts a 32-bit seed-based value multiple times by differing quantities to generate a semi-random output.",
        "code": """import math

def flawed_bits(n_bits=1_000_000, seed=42):

    if n_bits < 100 or n_bits % 2:
        raise ValueError("Number of bits must be an even integer greater than 100")

    state = seed & 0xFFFFFFFF
    if state == 0:
        raise ValueError("Seed must be nonzero after masking to 32 bits")

    bits = []

    for _ in range(n_bits // 2):

        state ^= (state << 13) & 0xFFFFFFFF
        state ^= state >> 17
        state ^= (state << 5) & 0xFFFFFFFF

        first = state & 1

        bits.extend([str(first), str(1 - first)])

    return "".join(bits)


bits = flawed_bits()
print(bits)
""",
    },


    {
        "name": "Biased Linear Congruential Generator (LCG)",
        "explanation_test": "Discrete Fourier Transform Spectral Test",
        "generator": "This biased LCG repeatedly updates an internal state using the current state, a multiplier, an incrementing value, and a modulus that determines the number of state bits. The function used is s_t+1 = (a * s_t + c) mod m where s_t is the current state, a is the multiplier, c is the incrementor, and m is the modulus.",
        "code": """import math

def flawed_bits(n=1_000_000, seed=42):
    if n < 1024 or n % 64:
        raise ValueError("n must be a multiple of 64 and at least 1024")

    state = seed & 0xFFFFFFFF
    block = []

    #Create block using LCG
    for _ in range(64):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        block.append((state >> 31) & 1)

    bits = ''.join(map(str, block * (n // 64)))

    return bits[:n]


bits = flawed_bits()
print(bits)
""",
    },
    {
        "name": "Fibonacci XOR LFSR",
        "explanation_test": "Linear Complexity Test",
        "generator": "This Fibonacci-based XOR LFSR shifts a seed value and generates 'random' new bits by XORing previous values. Analog Devices used a similar generator for the MAX7651/52 XOR LFSR.",
        "code": """import math

def flawed_bits(n_bits=1_000_000, seed=1):

    if n_bits < 0:
        raise ValueError("Number of bits must be non-negative")
    if not 0 < seed < (1 << 25):
        raise ValueError("Seed must be a nonzero 25-bit integer")

    state = seed
    mask = (1 << 25) - 1
    bits = []

    for _ in range(n_bits):
        bits.append(str((state >> 24) & 1))
        feedback = ((state >> 7) ^ (state >> 24)) & 1
        state = ((state << 1) & mask) | feedback

    return "".join(bits)

bits = flawed_bits()
print(bits)
""",
    },
    {
        "name": "Modular-Exponentiation (MODEXP) Generator",
        "explanation_test": "Serial Test",
        "generator": "This generator takes the modulus of a fixed base that is raised to a seed power.",
        "code": """import math

P = int(
    "987b6a6bf2c56a97291c445409920032499f9ee7ad128301b5d0254aa1a9633fdbd378"
    "d40149f1e23a13849f3d45992f5c4c6b7104099bc301f6005f9d8115e1", 16
)
G = int(
    "3844506a9456c564b8b8538e0cc15aff46c95e69600f084f0657c2401b3c244734b62ea"
    "9bb95be4923b9b7e84eeaf1a224894ef0328d44bc3eb3e983644da3f5", 16
)
SEED = int("7AB36982CE1ADF832019CDFEB2393CABDF0214EC", 16)

def flawed_bits(n_bits=1_000_000, seed=SEED):

    if n_bits < 0:
        raise ValueError("Number of bits must be non-negative")
    if not 0 < seed < (1 << 160):
        raise ValueError("Seed must be a nonzero 160-bit integer")

    exponent = seed 
    chunks = []

    for _ in range((n_bits + 511) // 512):
        x = pow(G, exponent, P)
        chunks.append(format(x, "0512b"))
        exponent = x & 1

    return "".join(chunks)[:n_bits]


bits = flawed_bits()   
print(bits)
""",
    },
]


OPTIONAL_PYTHON_CASES = [
    {
        "name": "LCG",
        "explanation_test": "Random Binary Matrix",
        "generator": "This LCG repeatedly updates an internal state using the current state, a multiplier, an incrementing value, and a modulus that determines the number of state bits. The function used is s_t+1 = (a * s_t + c) mod m where s_t is the current state, a is the multiplier, c is the incrementor, and m is the modulus.",
        "code": """import math

def flawed_bits(n_matrices=1000, seed=42):

    state = seed & 0xFFFFFFFF
    bits = []

    for _ in range(n_matrices):
        rows = []
        
        for _ in range(16):
            state = (1664525 * state + 1013904223) & 0xFFFFFFFF
            rows.append(state)

        for i in range(16):
            rows.append(rows[i] ^ rows[(i + 1) % 16])

        for row in rows:
            for shift in range(31, -1, -1):
                bits.append(str((row >> shift) & 1))

    return "".join(bits)[:1_000_000]

bits = flawed_bits()
print(bits)
""",
    },
    {
        "name": "IBM's RANDU",
        "explanation_test": "Overlapping/Periodic Template Matching Test",
        "generator": "IBM implemented a multiplicative LCG as their PRNG 'RANDU'.",
        "code": """def flawed_bits(n_bits=1_000_000):
    
    if n_bits < 0:
        raise ValueError("Number of bits must be non-negative")

    state = 1
    chunks = []

    for _ in range((n_bits + 7) // 8):
        state = (65539 * state) & 0x7FFFFFFF
        chunks.append(format(state & 0xFF, "08b"))

    return "".join(chunks)[:n_bits]

bits = flawed_bits()
print(bits)
""",
    },
    {
        "name": "LCG for Maurer's",
        "explanation_test": "Maurer’s Universal Statistical Test",
        "generator": "This LCG repeatedly updates an internal state using the current state, a multiplier, an incrementing value, and a modulus that determines the number of state bits. The function used is s_t+1 = (a * s_t + c) mod m where s_t is the current state, a is the multiplier, c is the incrementor, and m is the modulus.",
        "code": """import math

        def flawed_bits(n_bits=1_000_000, seed=1):

            if n_bits < 0:
                raise ValueError("Number of bits must be non-negative")

            state = seed & 0xFFFFFFFF
            bits = []

            for _ in range(n_bits):
                state = (1664525 * state + 1013904223) & 0xFFFFFFFF
                bits.append(str(state & 1))

            return "".join(bits)

        bits = flawed_bits()
        print(bits)
        """,
    },
    {
        "name": "Markov Chain for Approximate Entropy",
        "explanation_test": "Approximate Entropy Test",
        "generator": "A Markov chain is a mathematical matrix model that moves between multiple states as a function of time. Here it is combined with a linear congruential generator (LCG) to generate semi-random transition choice that determine the next state of the Markov chain matrix.",
        "code": """import hashlib
import math

def flawed_bits(n_bits=1_000_000, seed=b"markov-demo-1"):
    if n_bits < 0:
        raise ValueError("Number of bits must be non-negative")
    if not isinstance(seed, bytes):
        raise TypeError("Seed must be in byte")

    choices = hashlib.shake_256(seed).digest(n_bits + 1)
    state = choices[0] & 1
    bits = []

    for choice in choices[1:]:
        bits.append(str(state))
        if choice < 16:
            state ^= 1

    return "".join(bits)


bits = flawed_bits()
print(bits)
""",
    },
    {
        "name": "Micali-Schnorr Generator",
        "explanation_test": "Cumulative Sum Test",
        "generator": "This generator performs a modulus of the current state on two primes as demonstrates by the equation y = s^13mod(PQ).",
        "code": """import math


#Mirsenne primes
P = (1 << 521) - 1
Q = (1 << 607) - 1
MODULUS = P * Q
E = 13
N = MODULUS.bit_length()
K = N * (E - 2) // E 
R = N - K
SEED = (1 << (R - 1)) | 0x123456789ABCDEF0123456789ABCDEF


def flawed_bits(n_bits=1_000_000, seed=SEED):

    if n_bits < 0:
        raise ValueError("Number of bits must be non-negative")
    if not 0  < seed < (1 << R):
        raise ValueError(f"Seed must be a nonzero {R}-bit integer")
    if math.gcd(E, (P-1) * (Q-1)) != 1 or 80 * E >= N:
        raise ValueError("Invalid demonstration parameters")

    state = seed
    chunks = []

    for _ in range((n_bits + K - 1) // K):
        y = pow(state, E, MODULUS)
        state = y >> K
        output = state
        chunks.append(format(output, f"0{K}b"))

    return "".join(chunks)[:n_bits]



bits = flawed_bits()
print(bits)
""",
    },
    {
            "name": "32-bit XORShift for Random Excursions",
            "explanation_test": "Random Excursions Test",
            "generator": "A 32-bit XORShift shifts a 32-bit seed-based value multiple times by differing quantities to generate a semi-random output.",
            "code": """import math
    
def flawed_bits(n_bits=1_000_000, seed=1):

    if n_bits < 0 or n_bits % 2:
        raise ValueError("Number of bits must be a nonnegative even integer")
    if not 0 < seed < (1 << 32):
        raise ValueError("Seed must be a nonzero 32-bit integer")

    state = seed
    pairs = []

    for _ in range(n_bits // 2):
        state ^= (state << 13) & 0xFFFFFFFF
        state ^= state >> 17
        state ^= (state << 5) & 0xFFFFFFFF
        pairs.append("10" if state & 1 else "01")

    return "".join(pairs)


    bits = flawed_bits()
    print(bits) 
    """,
        },
]


# Optional tests are shared by both paths.
ALL_TESTS = MANDATORY_TESTS + OPTIONAL_TESTS


# ----------------------------- Main application -----------------------------

class RNGApp:
    BG = "#101827"
    PANEL = "#19263a"
    PANEL2 = "#22334b"
    TEXT = "#edf3fb"
    MUTED = "#a9bad0"
    ACCENT = "#57d6c5"
    ACCENT2 = "#83a8ff"
    GOOD = "#76d7a5"
    WARN = "#ffca75"

    def __init__(self, root):
        self.root = root
        self.root.title("RNG Lab | Randomness Explorer")
        self.root.geometry("1080x760")
        self.root.minsize(850, 620)
        self.responses = []
        self.path_choice = None
        self.stage_index = 0
        self.optional_mode = False
        self.optional_index = 0
        self.bitstreams = [self.make_bitstream(i) for i in range(5)]
        self.current_python = 0
        self.current_bit = 0
        self.active_test = 0
        self._image_refs = []
        self.configure_style()
        self.show_intro()

    def configure_style(self):
        self.root.configure(bg=self.BG)
        self.default_font = ("Segoe UI", 10)
        self.title_font = ("Segoe UI", 25, "bold")
        self.heading_font = ("Segoe UI", 16, "bold")
        self.root.option_add("*Font", self.default_font)

    def make_bitstream(self, index):
        # Deterministic demonstration streams, each with a different character.
        rng = random.Random(7301 + index * 91)
        if index == 0:
            return "01" * 512
        if index == 1:
            return "0" * 400 + "1" * 624
        if index == 2:
            return "".join(str(rng.getrandbits(1)) for _ in range(1024))
        if index == 3:
            # Repeating four-bit pattern.
            return ("0011" * 256)
        return "".join(str(rng.getrandbits(1)) for _ in range(1024))

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def header(self, eyebrow="PRNG LEARNING CHALLENGE", title="", subtitle=""):
        top = tk.Frame(self.root, bg=self.BG)
        top.pack(fill="x", padx=30, pady=(22, 10))
        tk.Label(top, text=eyebrow, fg=self.ACCENT, bg=self.BG,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(top, text=title, fg=self.TEXT, bg=self.BG,
                 font=self.title_font).pack(anchor="w", pady=(3, 2))
        if subtitle:
            tk.Label(top, text=subtitle, fg=self.MUTED, bg=self.BG,
                     wraplength=950, justify="left").pack(anchor="w")

    def panel(self, parent, padx=20, pady=16):
        frame = tk.Frame(parent, bg=self.PANEL, padx=padx, pady=pady,
                         highlightthickness=1, highlightbackground="#2d405a")
        return frame

    def label(self, parent, text, **kwargs):
        opts = dict(bg=self.PANEL, fg=self.TEXT, justify="left",
                    wraplength=900, anchor="w")
        opts.update(kwargs)
        return tk.Label(parent, text=text, **opts)

    def button(self, parent, text, command, primary=False, **kwargs):
        bg = self.ACCENT if primary else self.PANEL2
        fg = "#10202a" if primary else self.TEXT
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                         activebackground=self.ACCENT2, activeforeground="#10202a",
                         relief="flat", bd=0, padx=16, pady=10,
                         cursor="hand2", font=("Segoe UI", 10, "bold"),
                         **kwargs)

    def content_area(self):
        outer = tk.Frame(self.root, bg=self.BG)
        outer.pack(fill="both", expand=True, padx=30, pady=(8, 25))
        canvas = tk.Canvas(outer, bg=self.BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=self.BG)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw", width=980)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return inner

    def show_intro(self):
        self.clear()
        self.header(title="The Strengths and Weaknesses of Randomness",
                    subtitle="An interactive walkthrough of random number generators, bitstreams, and statistical testing.")
        body = self.content_area()
        card = self.panel(body, padx=26, pady=24)
        card.pack(fill="x", pady=10)
        # Create a small decorative PIL banner, then display it with ImageTk.
        image = Image.new("RGB", (900, 110), "#22334b")
        draw = ImageDraw.Draw(image)
        for x in range(0, 900, 18):
            height = 18 + ((x * 7) % 70)
            draw.rounded_rectangle((x, 100-height, x+9, 100), radius=3, fill="#57d6c5")
        photo = ImageTk.PhotoImage(image)
        self._image_refs.append(photo)
        tk.Label(card, image=photo, bg=self.PANEL).pack(fill="x", pady=(0, 18))
        self.label(card, "What is a random number?", font=self.heading_font).pack(anchor="w")
        self.label(card,
            "A random number is a value selected or generated that doesn't have a predictable pattern. "
            "They are used in many security applications such as seeds for LFSRs, initialization vectors for chain block ciphers, "
            "and secret keys since an attack should be unable to guess their values.  "
            "However, many number sequences can appear random while still containing some predictability.",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(8, 16))
        self.label(card, "What is an RNG?", font=self.heading_font).pack(anchor="w")
        self.label(card,
            "A true random number generator (TRNG) produces values that are unpredictable or statistically well-behaved. "
            "A pseudorandom number generator (PRNG) computes a deterministic sequence from an initial state or seed. "
            "Many PRNGs are used for security applications, but if a PRNG generator contains a weakness that makes the "
            "generated value predictable, attacks can use this predictability to break security.",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(8, 16))
        self.label(card, "Why test a random number?", font=self.heading_font).pack(anchor="w")
        self.label(card,
            "Statistical tests, such as those in the National Institute of Standards and Technology (NIST), "
            "can identify certain patterns or biases. While passing a test does not prove true randomness, "
            " and failing one does not immediatley identify the cause, they are useful tools to determine weakness in a system. ",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(8, 0))
        self.button(body, "Continue to NIST overview  →", self.show_nist, primary=True).pack(anchor="e", pady=18)

    def show_nist(self):
        self.clear()
        self.header(title="The NIST Statistical Test Suite",
                    subtitle="A guided introduction to statistical tests for binary sequences.")
        body = self.content_area()
        card = self.panel(body, padx=25, pady=22)
        card.pack(fill="x", pady=10)
        self.label(card, "NIST SP 800-22", font=self.heading_font).pack(anchor="w")
        self.label(card,
            "The NIST Statistical Test Suite (STS) is a free ANSI C program that runs 15 statistical tests on a stream of "
            "bits to see whether it looks random. It is the standard first check for hardware random number "
            "generators (RNGs) and software pseudorandom number generators (PRNGs), and you can compile it "
            "yourself from NIST's source code.",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(0, 0))
        self.label(card, "How it decides: ", font=self.heading_font).pack(anchor="w")
        how_bullets = (
            "\u2022 Every test assumes the null hypothesis: the sequence is random.\n"
            "\u2022 Each test turns your bits into a P-value: the probability that a perfect random generator would produce a sequence that looks less random than yours. A P-value near 0 means your data looks very non-random.\n"
            "\u2022 You choose a significance level α (default 0.01). If P ≥ α the sequence passes that test; if P < α it fails.\n"
            "\u2022 Because of that, a perfect generator still fails about 1% of sequences at α = 0.01. That is why you always test many sequences and judge the whole group "
        )
        self.label(card,how_bullets,bg=self.PANEL,fg=self.MUTED,justify="left").pack(anchor="w", pady=(0, 14))
        self.label(card, "The workflow has 5 stages: ", font=self.heading_font).pack(anchor="w")
        stages_bullets = (
            "\u2022 1) Pick the generator to evaluate.\n"
            "\u2022 2) Generate several binary sequences of a fixed length n and save them to a file.\n"
            "\u2022 3) Run the test suite on that file.\n"
            "\u2022 4) Look at the P-values the suite writes out.\n"
            "\u2022 5) Decide pass or fail by looking at the pass rate and the spread of P-values across all sequences."
        )
        self.label(card,stages_bullets,bg=self.PANEL,fg=self.MUTED,justify="left").pack(anchor="w", pady=(0, 14))
        self.label(card, "How this lab runs", font=self.heading_font).pack(anchor="w")
        self.label(card,
            "Instead of downloading and running the NIST test suite yourself, this lab will run each of the tests for you. "
            "As an additional learning activity after the challenge, you can download the tests yourself and run them on the provided "
            "random number sequences to learn how to use NIST's C code. "
            "This challenge requires you run five of the NIST challenges: Frequency (Monobit), Runs, Discrete Fourier Transform Spectral, "
            "Linear Complexity, and the Serial test. Six additional tests are available for optional further learning. ",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(0, 14))
        note = tk.Label(card,
            text="Keep in mind: Passing these tests does not prove a generator is secure. NIST says statistical testing is a useful first step but cannot replace cryptanalysis.",
            bg="#3a3022",
            fg=self.WARN,
            padx=12,
            pady=12,
            wraplength=900,
            justify="left"
        )
        note.pack(fill="x")
        self.button(body, "Choose an analysis path  →", self.show_choice, primary=True).pack(anchor="e", pady=18)

    def show_choice(self):
        self.clear()
        self.header(
            title="Choose your analysis path",
            subtitle="Both paths contain five required stages, followed by six optional test activities.")
        body = self.content_area()
        row = tk.Frame(body, bg=self.BG)
        row.pack(fill="both", expand=True, pady=12)

        for title, desc, choice in [
            ("Analyze Python code", "Inspect five Python examples that emulate different random number generators. Download each code sample, "
             "analyze how it generates a random number, and record your observations.", "python"),
            ("Analyze bitstreams","Explore five binary sequences and run each of the five required tests on each sequence. "
             "Explain what each test indicates and the possible weakness caused by them. ", "bits"),
        ]:
            card = self.panel(row, padx=22, pady=22)
            card.pack(side="left", fill="both", expand=True, padx=6)
            self.label(card, title, font=self.heading_font).pack(anchor="w")
            self.label(card, desc, bg=self.PANEL, fg=self.MUTED, wraplength=300, justify="left").pack(anchor="w", pady=(10, 20), fill="x")
            self.button(card,"Select this path  →", lambda c=choice: self.start_path(c), primary=True).pack(anchor="w")
        self.button(body, "Back", self.show_nist).pack(anchor="w", pady=10)
        self.button(
            body,
            "Skip to optional bitstream analysis  →",
            self.skip_to_optional_bitstream,
            primary=True
        ).pack(anchor="e", pady=10)

    def start_path(self, choice):
        self.path_choice = choice
        self.stage_index = 0
        self.optional_mode = False
        if choice == "python":
            self.show_python_stage()
        else:
            self.show_bit_stage()

    def add_response_box(self, parent, test_name):
        self.label(parent, "Your observations / interpretation", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(14, 5))
        text = tk.Text(parent, height=4, wrap="word", bg="#0e1725", fg=self.TEXT,
                       insertbackground=self.TEXT, relief="flat", padx=10, pady=8)
        text.pack(fill="x")
        existing = next((r["response"] for r in self.responses if r["test"] == test_name), "")
        if existing:
            text.insert("1.0", existing)
        return text

    def add_optional_response_box(self, parent, name):
        self.label(parent, "Your response", font=self.heading_font).pack(anchor="w", pady=(12, 5))
        response = tk.Text(parent, height=6, wrap="word", bg="#0b1320", fg=self.TEXT,
                           insertbackground=self.TEXT, relief="flat", padx=12, pady=10,
                           font=("Segoe UI", 10))
        response.pack(fill="x", pady=5)
        existing = next((r["response"] for r in self.responses if r["test"] == name), "")
        if existing:
            response.insert("1.0", existing)
        return response

    def save_response(self, test_name, widget):
        value = widget.get("1.0", "end").strip()
        found = False
        for record in self.responses:
            if record["test"] == test_name:
                record["response"] = value
                found = True
                break
        if not found:
            self.responses.append({"test": test_name, "response": value})

    def submit_optional_response(self, name, response):
        answer = response.get("1.0", "end-1c").strip()

        if not answer:
            messagebox.showwarning(
                "Empty response",
                "Please enter an answer before submitting."
            )
            return

        # Save the newly submitted answer
        self.save_response(name, response)

        messagebox.showinfo(
            "Response submitted",
            "Your optional test response has been submitted successfully."
        )

    def show_python_stage(self):
        self.clear()
        case = PYTHON_CASES[self.stage_index]
        self.header(eyebrow=f"PYTHON CODE PATH  •  REQUIRED STAGE {self.stage_index + 1} OF 5",
                    title=case["name"], subtitle="Read the generator and related test descriptions, inspect the code, and record what in the generator could cause the test to fail.")
        body = self.content_area()
        card = self.panel(body, padx=22, pady=20)
        card.pack(fill="x", pady=8)
        self.label(card, "Generator overview", font=self.heading_font).pack(anchor="w")
        self.label(card, case["generator"], bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(7, 14))
        self.label(card, "Python example", font=self.heading_font).pack(anchor="w")

        # One row holding the code (left) and the related test (right)
        row = tk.Frame(card, bg=self.PANEL)
        row.pack(fill="x", pady=(8, 8))
        row.columnconfigure(0, weight=1)   # code side stretches
        row.columnconfigure(1, weight=0)   # test side keeps its own width

        # ---- Left: code box + download button ----
        left = tk.Frame(row, bg=self.PANEL)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

        code_box = tk.Text(left, height=13, width=10, wrap="none", bg="#0b1320",
                           fg="#b8e7df", insertbackground=self.TEXT, relief="flat",
                           padx=12, pady=10, font=("Consolas", 10))
        code_box.pack(fill="both", expand=True)
        code_box.insert("1.0", case["code"])
        code_box.configure(state="disabled")

        self.button(left, "Download this .py sample", lambda: self.download_text(
            case["code"], case["name"].lower().replace(" ", "_") + ".py")
        ).pack(anchor="w", pady=(8, 0))

        # ---- Right: related NIST test ----
        test_name = case.get("explanation_test")
        if test_name:
            right = self.panel(row, padx=15, pady=12)
            right.grid(row=0, column=1, sticky="nsew")

            self.label(right, "Related NIST test", font=self.heading_font,
                       wraplength=240).pack(anchor="w", pady=(0, 8))

            btn = self.button(right, f"ⓘ  {test_name}",
                              lambda t=test_name: self.explain_test_by_name(t))
            btn.configure(wraplength=220, justify="center")
            btn.pack(anchor="w")
        response = self.add_response_box(card, case["name"])
        controls = tk.Frame(body, bg=self.BG)
        controls.pack(fill="x", pady=15)
        self.button(controls, "Save response", lambda: self.save_response(case["name"], response)).pack(side="left")
        if self.stage_index > 0:
            self.button(controls, "← Previous", self.previous_python).pack(side="left", padx=8)
        next_text = "Next stage  →" if self.stage_index < 4 else "Complete required stages  →"
        self.button(controls, next_text, lambda: self.advance_python(response), primary=True).pack(side="right")

    def previous_python(self):
        self.stage_index -= 1
        self.show_python_stage()

    def advance_python(self, response):
        case = PYTHON_CASES[self.stage_index]
        self.save_response(case["name"], response)
        if self.stage_index < 4:
            self.stage_index += 1
            self.show_python_stage()
        else:
            self.show_checkpoint()

    def show_bit_stage(self):
        self.clear()

        bitstream_files = [
        "number_04.txt",
        "number_10.txt",
        "number_03.txt",
        "number_05.txt",
        "number_11.txt"
        ]


        with open(f"PseudorandomNumbers/required_failing_numbers/{bitstream_files[self.stage_index]}", "r") as file:
            stream = file.read().strip()
            
        name = f"Bitstream {self.stage_index + 1}"
        self.header(eyebrow=f"BITSTREAM PATH  •  REQUIRED STAGE {self.stage_index + 1} OF 5",
                    title=name, subtitle="Inspect the beginning of the sequence, download the complete stream, and run the test activities.")
        body = self.content_area()
        card = self.panel(body, padx=22, pady=18)
        card.pack(fill="x", pady=8)
        self.label(card, "First 100 bits", font=self.heading_font).pack(anchor="w")
        preview = tk.Text(card, height=4, wrap="char", bg="#0b1320", fg="#b8e7df",
                          relief="flat", padx=10, pady=2, font=("Consolas", 11))
        preview.pack(fill="x", pady=2)
        preview.insert("1.0", stream[:100])
        preview.configure(state="disabled")
        self.label(card, f"Full stream length: {len(stream):,} bits", bg=self.PANEL, fg=self.MUTED).pack(anchor="w")
        self.button(card, "Download full bitstream (.txt)",
                    lambda: self.download_text(stream, f"bitstream_{self.stage_index + 1}.txt")).pack(anchor="w", pady=8)

        test_area = self.panel(card, padx=15, pady=14)
        test_area.pack(fill="x", pady=(12, 5))
        self.label(test_area, "Five required tests", font=self.heading_font).pack(anchor="w", pady=(0, 8))
        btnrow = tk.Frame(test_area, bg=self.PANEL)
        btnrow.pack(fill="x")

        for i, test in enumerate(MANDATORY_TESTS):
            btn = self.button(
                btnrow,
                f"{i+1}. {test['name']}",
                lambda idx=i: self.explain_test(idx)
            )

            btn.configure(
                wraplength=130,
                justify="center",
                anchor="center"
            )

            btn.grid(
                row=0,
                column=i,
                padx=5,
                pady=3,
                sticky="nsew"
            )

            btnrow.columnconfigure(i, weight=1, uniform="buttons")
        runrow = tk.Frame(test_area, bg=self.PANEL)
        runrow.pack(fill="x", anchor="w")
        self.run_choice = tk.StringVar(value=MANDATORY_TESTS[0]["name"])
        menu = tk.OptionMenu(runrow, self.run_choice, *[t["name"] for t in MANDATORY_TESTS])
        menu.configure(bg="#304765", fg=self.TEXT, activebackground=self.ACCENT2,
                       activeforeground="#10202a", highlightthickness=1,
                       highlightbackground=self.ACCENT2, relief="flat",
                       font=("Segoe UI", 11, "bold"), padx=12, pady=7,
                       indicatoron=True, width=28)
        menu["menu"].configure(bg=self.PANEL2, fg=self.TEXT,
                               activebackground=self.ACCENT2, activeforeground="#10202a",
                               font=("Segoe UI", 10))
        menu.pack(side="left", padx=(0, 10))
        self.button(runrow, "▶  RUN SELECTED TEST", lambda: self.run_bit_test(stream),
                    primary=True).pack(side="left")
        tk.Label(test_area, text="TEST RESULT  •  Select and copy the text below",
                 bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12, 4))
        self.output_label = tk.Text(test_area, height=4, wrap="word", bg="#0b1320",
                                    fg=self.TEXT, insertbackground=self.TEXT,
                                    relief="flat", padx=12, pady=10,
                                    font=("Segoe UI", 10), selectbackground="#365a80")
        self.output_label.pack(fill="x", pady=(0, 8))
        self.output_label.insert("1.0", "Choose a test from the drop-down menu, then select RUN SELECTED TEST.")
        self.output_label.configure(state="disabled")
        response = self.add_response_box(card, name)
        controls = tk.Frame(body, bg=self.BG)
        controls.pack(fill="x", pady=15)
        self.button(controls, "Save response", lambda: self.save_response(name, response)).pack(side="left")
        if self.stage_index > 0:
            self.button(controls, "← Previous", self.previous_bit).pack(side="left", padx=8)
        next_text = "Next bitstream  →" if self.stage_index < 4 else "Complete required stages  →"
        self.button(controls, next_text, lambda: self.advance_bit(response), primary=True).pack(side="right")

    def previous_bit(self):
        self.stage_index -= 1
        self.show_bit_stage()

    def advance_bit(self, response):
        name = f"Bitstream {self.stage_index + 1}"
        self.save_response(name, response)
        if self.stage_index < 4:
            self.stage_index += 1
            self.show_bit_stage()
        else:
            self.show_checkpoint()

    def themed_popup(self, title, detail):
        """Show a themed in-app explanation window instead of a system error-style dialog."""
        popup = tk.Toplevel(self.root)
        popup.title(title)
        popup.configure(bg=self.BG)
        popup.transient(self.root)
        popup.grab_set()
        popup.geometry("560x300")
        popup.minsize(420, 240)

        outer = tk.Frame(popup, bg=self.PANEL, padx=24, pady=22,
                         highlightthickness=1, highlightbackground="#2d405a")
        outer.pack(fill="both", expand=True, padx=14, pady=14)
        tk.Label(outer, text="TEST EXPLANATION", bg=self.PANEL, fg=self.ACCENT,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(outer, text=title, bg=self.PANEL, fg=self.TEXT,
                 font=("Segoe UI", 17, "bold"), wraplength=490,
                 justify="left").pack(anchor="w", pady=(5, 12))
        tk.Label(outer, text=detail, bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 10), wraplength=490,
                 justify="left").pack(anchor="w", fill="x", expand=True)
        self.button(outer, "Close", popup.destroy, primary=True).pack(anchor="e", pady=(18, 0))

    def explain_test(self, index):
        test = MANDATORY_TESTS[index]
        self.themed_popup(test["name"], test["detail"])

    def explain_optional_test(self, index):
        test = OPTIONAL_TESTS[index]
        self.themed_popup(test["name"], test["detail"])

    def explain_test_by_name(self, test_name):
        """Show the popup for a test looked up by its name."""
        for test in ALL_TESTS:
            if test["name"] == test_name:
                self.themed_popup(test["name"], test["detail"])
                return
        messagebox.showwarning("Test not found",
                                f"No explanation is available for: {test_name}")

    def run_bit_test(self, stream=None):
        # Use the supplied bitstream, or select one from the hardcoded list
        if stream is None:
            stream = self.bitstreams[self.stage_index]

        if not stream:
            self.set_test_output("No bitstream is available.")
            return

        name = self.run_choice.get()

        try:
            self.set_test_output(
                f"Calculating {name} on {len(stream):,} bits..."
            )
            self.root.update_idletasks()

            result = run_test(stream, name)
            self.set_test_output(format_result(result))

        except Exception as exc:
            self.set_test_output(
                f"Test error: {type(exc).__name__}: {exc}"
            )

    def set_test_output(self, text):
        self.output_label.configure(state="normal")
        self.output_label.delete("1.0", "end")
        self.output_label.insert("1.0", text)
        self.output_label.configure(state="disabled")


    def show_checkpoint(self):
        self.clear()
        self.header(title="Five required stages complete",
                    subtitle="Choose what you would like to do next.")
        body = self.content_area()
        card = self.panel(body, padx=26, pady=24)
        card.pack(fill="x", pady=12)
        self.label(card, "Your progress is saved in this session.", font=self.heading_font).pack(anchor="w")
        self.label(card,
            "You can explore the other analysis path, try six optional test concepts, "
            "or finish and download your written observations.",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(8, 18))
        self.button(card, "Restart and choose the other path", self.restart_other).pack(fill="x", pady=5)
        self.button(card, "Explore 6 optional tests", self.show_optional).pack(fill="x", pady=5)
        self.button(card, "Finish and download responses", self.show_finish, primary=True).pack(fill="x", pady=5)

    def restart_other(self):
        other = "bits" if self.path_choice == "python" else "python"
        self.start_path(other)

    def skip_to_optional_bitstream(self):
        """Allow users to bypass mandatory stages and go directly to optional bitstream tests."""

        self.path_choice = "bits"
        self.optional_mode = True
        self.optional_index = 0

        self.show_optional_stage()


    def show_optional_complete(self):
        self.clear()

        self.header(
            title="Optional analysis complete!",
            subtitle="You have completed all six optional bitstream activities."
        )

        body = self.content_area()

        card = self.panel(body, padx=26, pady=24)
        card.pack(fill="x", pady=12)

        self.label(
            card,
            "Well done! You have completed the required and optional analysis stages.",
            font=self.heading_font
        ).pack(anchor="w", pady=(0, 10))

        self.label(
            card,
            f"You have saved {len(self.responses)} response entries during this session. "
            "You can download all your observations or restart your analysis path.",
            bg=self.PANEL,
            fg=self.MUTED
        ).pack(anchor="w", pady=(0, 20))

        self.button(
            card,
            "Download all responses (.txt)",
            self.download_responses,
            primary=True
        ).pack(fill="x", pady=6)

        self.button(card, "Restart and choose the other path", self.restart_other).pack(fill="x", pady=5)

    def show_optional(self):
        """Start six optional stages matching the selected analysis path."""
        self.optional_index = 0
        self.show_optional_stage()

    def show_optional_stage(self):
        self.clear()
        if not hasattr(self, "optional_index"):
            self.optional_index = 0

        optional_bitstream_files = [
        "number_08.txt",
        "number_07.txt",
        "number_06.txt",
        "number_01.txt",
        "number_02.txt",
        "number_09.txt"
        ]


        with open(f"PseudorandomNumbers/optional_failing_numbers/{optional_bitstream_files[self.optional_index]}", "r") as file:
            stream = file.read().strip()
            
        name = f"Bitstream {self.optional_index + 1}"
        key = f"Optional Test {self.optional_index + 1}"

        self.header(eyebrow=f"BITSTREAM PATH  •  OPTIONAL STAGE {self.optional_index + 1} OF 6",
                    title=name, subtitle="Inspect the beginning of the sequence, download the complete stream, and run the test activities.")
        body = self.content_area()
        card = self.panel(body, padx=22, pady=18)
        card.pack(fill="x", pady=8)
        self.label(card, "First 100 bits", font=self.heading_font).pack(anchor="w")
        preview = tk.Text(card, height=4, wrap="char", bg="#0b1320", fg="#b8e7df",
                            relief="flat", padx=10, pady=2, font=("Consolas", 11))
        preview.pack(fill="x", pady=2)
        preview.insert("1.0", stream[:100])
        preview.configure(state="disabled")
        self.label(card, f"Full stream length: {len(stream):,} bits", bg=self.PANEL, fg=self.MUTED).pack(anchor="w")
        self.button(card, "Download full bitstream (.txt)",
                    lambda: self.download_text(stream, f"bitstream_{self.optional_index + 1}.txt")).pack(anchor="w", pady=8)

        test_area = self.panel(card, padx=15, pady=14)
        test_area.pack(fill="x", pady=(12, 5))
        self.label(test_area, "Six optional tests", font=self.heading_font).pack(anchor="w", pady=(0, 8))
        btnrow = tk.Frame(test_area, bg=self.PANEL)
        btnrow.pack(fill="x")

        for i, test in enumerate(OPTIONAL_TESTS):
            btn = self.button(
                btnrow,
                f"{i+1}. {test['name']}",
                lambda idx=i: self.explain_optional_test(idx)
            )

            btn.configure(
                wraplength=130,
                justify="center",
                anchor="center"
            )

            btn.grid(
                row=0,
                column=i,
                padx=5,
                pady=3,
                sticky="nsew"
            )

            btnrow.columnconfigure(i, weight=1, uniform="buttons")
        runrow = tk.Frame(test_area, bg=self.PANEL)
        runrow.pack(fill="x", anchor="w")
        self.run_choice = tk.StringVar(value=OPTIONAL_TESTS[0]["name"])
        menu = tk.OptionMenu(runrow, self.run_choice, *[t["name"] for t in OPTIONAL_TESTS])
        menu.configure(bg="#304765", fg=self.TEXT, activebackground=self.ACCENT2,
                        activeforeground="#10202a", highlightthickness=1,
                        highlightbackground=self.ACCENT2, relief="flat",
                        font=("Segoe UI", 11, "bold"), padx=12, pady=7,
                        indicatoron=True, width=28)
        menu["menu"].configure(bg=self.PANEL2, fg=self.TEXT,
                                activebackground=self.ACCENT2, activeforeground="#10202a",
                                font=("Segoe UI", 10))
        menu.pack(side="left", padx=(0, 10))
        self.button(runrow, "▶  RUN SELECTED TEST", lambda: self.run_bit_test(stream),
                    primary=True).pack(side="left")
        tk.Label(test_area, text="TEST RESULT  •  Select and copy the text below",
                    bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(12, 4))
        self.output_label = tk.Text(test_area, height=4, wrap="word", bg="#0b1320",
                                    fg=self.TEXT, insertbackground=self.TEXT,
                                    relief="flat", padx=12, pady=10,
                                    font=("Segoe UI", 10), selectbackground="#365a80")
        self.output_label.pack(fill="x", pady=(0, 8))
        self.output_label.insert("1.0", "Choose a test from the drop-down menu, then select RUN SELECTED TEST.")
        self.output_label.configure(state="disabled")
        response = self.add_optional_response_box(card, key)
        controls = tk.Frame(body, bg=self.BG)
        controls.pack(fill="x", pady=15)
        self.button(controls, "Save response",
            lambda: self.save_response(key, response)).pack(side="left")
        if self.optional_index > 0:
            self.button(controls, "← Previous", self.previous_optional).pack(side="left", padx=8)
        next_text = (
            "Next optional test  →"
            if self.optional_index < 5
            else "Complete optional tests  →"
        )

        self.button(
            controls,
            next_text,
            lambda: self.advance_optional(response),
            primary=True
        ).pack(side="right")

    def advance_optional(self, response):
        answer = response.get("1.0", "end-1c").strip()

        if not answer:
            messagebox.showwarning(
                "Empty response",
                "Please enter an answer before continuing."
            )
            return

        self.save_response(
            f"Optional Test {self.optional_index + 1}",
            response
        )

        if self.optional_index < 5:
            self.optional_index += 1
            self.show_optional_stage()
        else:
            self.show_optional_complete()


    def previous_optional(self):
        if self.optional_index > 0:
            self.optional_index -= 1
            self.show_optional_stage()

    def run_optional_bit_test(self, stream, index):
        self.set_optional_output("Running optional test: [                    ] 0%", disabled=False)
        self.animate_optional_bit_test(stream, index, 0)

    def set_optional_output(self, text, disabled=True):
        self.optional_output.configure(state="normal")
        self.optional_output.delete("1.0", "end")
        self.optional_output.insert("1.0", text)
        if disabled:
            self.optional_output.configure(state="disabled")

    def animate_optional_bit_test(self, stream, index, progress):
        name, description = OPTIONAL_TESTS[index]
        if progress < 100:
            filled = progress // 5
            bar = "█" * filled + "░" * (20 - filled)
            self.set_optional_output(f"Running {name}: [{bar}] {progress}%", disabled=False)
            self.root.after(45, lambda: self.animate_optional_bit_test(stream, index, progress + 10))
            return
        result = self.calculate_optional_test(stream, index)
        self.set_optional_output(result, disabled=True)

    def calculate_optional_test(self, bits, index):
        n = len(bits)
        if index == 0:  # Poker: four-bit word counts
            words = [bits[i:i+4] for i in range(0, n - 3, 4)]
            counts = {format(i, "04b"): 0 for i in range(16)}
            for word in words:
                counts[word] += 1
            distinct = sum(value > 0 for value in counts.values())
            return f"Poker demonstration: {len(words)} non-overlapping 4-bit words; {distinct} of 16 possible patterns appeared. Pattern counts: " + ", ".join(f"{k}={v}" for k, v in counts.items()) + "."
        if index == 1:  # Cumulative sums
            walk = 0
            peak = 0
            for bit in bits:
                walk += 1 if bit == "1" else -1
                peak = max(peak, abs(walk))
            return f"Cumulative sums demonstration: final walk position = {walk}; maximum absolute distance from zero = {peak}. The formal test evaluates the walk statistic against a reference distribution."
        if index == 2:  # Approximate entropy, compare 2-bit and 3-bit frequencies
            def phi(m):
                counts = {}
                extended = bits + bits[:m-1]
                for i in range(n):
                    pattern = extended[i:i+m]
                    counts[pattern] = counts.get(pattern, 0) + 1
                return sum((c/n) * math.log(c/n) for c in counts.values() if c)
            value = phi(2) - phi(3)
            return f"Approximate entropy demonstration: phi(2) = {phi(2):.4f}; phi(3) = {phi(3):.4f}; approximate entropy = {value:.4f}. This compact estimate is descriptive, not the official NIST p-value."
        if index == 3:  # Linear complexity proxy
            runs = 1 + sum(bits[i] != bits[i-1] for i in range(1, n))
            transitions = sum(bits[i] != bits[i-1] for i in range(1, n))
            return f"Linear complexity concept check: {transitions} bit transitions were observed across {n} bits. This is not a Berlekamp–Massey linear-complexity calculation; it is a simple structural indicator only."
        if index == 4:  # Maurer-inspired repeated word distances
            width = 4
            seen = {}
            distances = []
            for i in range(0, n - width + 1, width):
                word = bits[i:i+width]
                if word in seen:
                    distances.append(i // width - seen[word])
                seen[word] = i // width
            avg = sum(distances) / len(distances) if distances else 0
            return f"Maurer-inspired demonstration: {len(distances)} repeated 4-bit word gaps were found; average gap = {avg:.2f} words. The official Universal test uses a more specific estimator and calibration."
        # Random excursions: visits to states in a cumulative walk
        walk = 0
        visits = {}
        for bit in bits:
            walk += 1 if bit == "1" else -1
            if walk == 0:
                visits[0] = visits.get(0, 0) + 1
            elif -4 <= walk <= 4:
                visits[walk] = visits.get(walk, 0) + 1
        summary = ", ".join(f"state {k}: {v}" for k, v in sorted(visits.items()))
        return f"Random excursions concept demonstration: visits to selected walk states: {summary or 'none'}. The formal NIST test has cycle-count and sample-size requirements."

    def show_finish(self):
        self.clear()
        self.header(title="Lab complete",
                    subtitle="Your written observations are collected. Download them as a text file.")
        body = self.content_area()
        card = self.panel(body, padx=26, pady=24)
        card.pack(fill="x", pady=12)
        self.label(card, f"Saved response entries: {len(self.responses)}",
                   font=self.heading_font).pack(anchor="w")
        self.label(card,
            "The output file uses one entry per activity in the format:\n"
            "<test name>, user response: <your text>",
            bg=self.PANEL, fg=self.MUTED).pack(anchor="w", pady=(10, 16))
        self.button(card, "Download all responses (.txt)", self.download_responses,
                    primary=True).pack(anchor="w")
        self.button(body, "Return to start", self.show_intro).pack(anchor="w", pady=12)

    def download_text(self, content, suggested_name):
        path = filedialog.asksaveasfilename(
            defaultextension=Path(suggested_name).suffix,
            initialfile=suggested_name,
            filetypes=[("Text / Python files", "*.txt *.py"), ("All files", "*.*")])
        if path:
            try:
                Path(path).write_text(content, encoding="utf-8")
                messagebox.showinfo("Download saved", f"File saved to:\n{path}")
            except OSError as exc:
                messagebox.showerror("Could not save file", str(exc))

    def download_responses(self):
        lines = [
            f"{record['test']}, user response: {record['response']}"
            for record in self.responses
        ]
        content = "\n".join(lines) if lines else "No responses were entered."
        self.download_text(content, "rng_lab_responses.txt")


def main():
    root = tk.Tk()
    RNGApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
