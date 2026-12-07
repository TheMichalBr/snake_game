import tkinter as tk
import random
import json
import math
import os
import sys
import ctypes
from collections import deque

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

# ---------------------------------------------------------------- nastavení
SIRKA = 500
VYSKA = 580
VELIKOST_BUNKY = 20
HORNI_OKRAJ = 50
SPODNI_OKRAJ = 10
PADDING = 10

SLOUPCE = (SIRKA - 2 * PADDING) // VELIKOST_BUNKY      # 24
RADKY = (VYSKA - HORNI_OKRAJ - SPODNI_OKRAJ) // VELIKOST_BUNKY  # 26

ZAKLADNI_RYCHLOST = 120   # ms mezi kroky na začátku
MIN_RYCHLOST = 55         # nejrychlejší možná hra
ZRYCHLENI_NA_BOD = 2      # o kolik ms se hra zrychlí za každý bod
BONUS_KAZDYCH = 5         # po kolika bodech se objeví bonus
BONUS_DOBA = 50           # kolik kroků bonus vydrží
BONUS_BODY = 3

if getattr(sys, "frozen", False):
    SLOZKA = os.path.dirname(sys.executable)  # složka, kde leží .exe
else:
    SLOZKA = os.path.dirname(os.path.abspath(__file__))  # složka, kde leží .py

SOUBOR_SKORE = os.path.join(SLOZKA, "snake_highscore.json")

SMERY = {
    "up": (0, -1), "w": (0, -1),
    "down": (0, 1), "s": (0, 1),
    "left": (-1, 0), "a": (-1, 0),
    "right": (1, 0), "d": (1, 0),
}


def zakulaceny_obdelnik(platno, x0, y0, x1, y1, r, **kw):
    """Obdélník se zaoblenými rohy (polygon s vyhlazením)."""
    body = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
            x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
            x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return platno.create_polygon(body, smooth=True, **kw)


class Tlacitko:
    """Tlačítko nakreslené přímo na plátně: zaoblené rohy, záře při najetí,
    efekt stisknutí. Příkaz se spustí až po uvolnění myši nad tlačítkem."""
    POZADI = "#111111"
    OBRYS = "#2a2a2a"
    STIN = "#050505"

    def __init__(self, platno, x, y, text, command, barva="lime", sirka=220, vyska=50):
        self.platno = platno
        self.command = command
        self.barva = barva
        self.x, self.y = x, y
        self.hover = False
        self.stisknuto = False
        self.tag = f"tl{id(self)}"
        self.hranice = (x - sirka // 2, y - vyska // 2, x + sirka // 2, y + vyska // 2)
        x0, y0, x1, y1 = self.hranice

        self.stin = zakulaceny_obdelnik(platno, x0, y0 + 4, x1, y1 + 4, 16,
                                        fill=self.STIN, outline="", tags=self.tag)
        self.telo = zakulaceny_obdelnik(platno, x0, y0, x1, y1, 16, fill=self.POZADI,
                                        outline=self.OBRYS, width=2, tags=self.tag)
        self.text = platno.create_text(x, y, text=text, fill=barva,
                                       font=("Franklin Gothic", 18, "bold"),
                                       tags=self.tag)

        platno.tag_bind(self.tag, "<Enter>", self._vstup)
        platno.tag_bind(self.tag, "<Leave>", self._odchod)
        platno.tag_bind(self.tag, "<ButtonPress-1>", self._stisk)
        platno.tag_bind(self.tag, "<ButtonRelease-1>", self._uvolni)

    def miks(self, podil):
        """Tmavé pozadí smíchané s barvou tlačítka (pro záři a zvýraznění)."""
        r, g, b = (v // 257 for v in self.platno.winfo_rgb(self.barva))
        zaklad = 17
        mix = lambda c: int(zaklad * (1 - podil) + c * podil)
        return f"#{mix(r):02x}{mix(g):02x}{mix(b):02x}"

    def _uvnitr(self, e):
        x0, y0, x1, y1 = self.hranice
        return x0 <= e.x <= x1 and y0 <= e.y <= y1

    def _vstup(self, e):
        self.hover = True
        self.platno.config(cursor="hand2")
        self._vzhled()

    def _odchod(self, e):
        if self._uvnitr(e):      # přechod mezi částmi téhož tlačítka
            return
        self.hover = self.stisknuto = False
        self.platno.config(cursor="")
        self._vzhled()

    def _stisk(self, e):
        self.stisknuto = True
        self._vzhled()

    def _uvolni(self, e):
        if not self.stisknuto:
            return
        self.stisknuto = False
        self._vzhled()
        if self._uvnitr(e):
            self.command()

    def _vzhled(self):
        if self.stisknuto:
            pozadi, stin, dy = self.miks(0.28), self.STIN, 2
        elif self.hover:
            pozadi, stin, dy = self.miks(0.14), self.miks(0.5), 0
        else:
            pozadi, stin, dy = self.POZADI, self.STIN, 0
        obrys = self.barva if (self.hover or self.stisknuto) else self.OBRYS
        self.platno.itemconfig(self.telo, fill=pozadi, outline=obrys)
        self.platno.itemconfig(self.stin, fill=stin)
        self.platno.itemconfig(self.text, fill=self.barva)
        self.platno.coords(self.text, self.x, self.y + dy)

    def nastav(self, text=None, barva=None):
        if text is not None:
            self.platno.itemconfig(self.text, text=text)
        if barva is not None:
            self.barva = barva
        self._vzhled()


class SnakeGame:
    def __init__(self, okno):
        self.okno = okno
        self.okno.title("Snake")
        self.okno.configure(bg="black")
        self.okno.geometry(f"{SIRKA}x{VYSKA}")
        self.okno.resizable(False, False)

        self.platno = tk.Canvas(self.okno, width=SIRKA, height=VYSKA,
                                bg="black", highlightthickness=0)
        self.platno.pack()

        self.tlacitka = []
        self.smycka_id = None
        self.menu_id = None
        self.stav = "menu"
        self.pruchozi = False          # False = zdi zabíjejí, True = průchod skrz
        self.highscore = self.nacti_highscore()
        self.blikajici_skore = 0
        self.takt = 0
        self.castice = []
        self.plovouci = []
        self.fx_id = None

        self.okno.bind("<KeyPress>", self.klavesa)
        self.menu_okno()

    # ------------------------------------------------------------ highscore
    def nacti_highscore(self):
        vychozi = {"zdi": 0, "pruchod": 0}
        try:
            with open(SOUBOR_SKORE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k in vychozi:
                vychozi[k] = int(data.get(k, 0))
        except Exception:
            pass
        return vychozi

    def uloz_highscore(self):
        try:
            with open(SOUBOR_SKORE, "w", encoding="utf-8") as f:
                json.dump(self.highscore, f)
        except Exception:
            pass

    @property
    def rezim(self):
        return "pruchod" if self.pruchozi else "zdi"

    # --------------------------------------------------------------- scény
    def vycisti_scenu(self):
        for id_ in (self.smycka_id, self.menu_id, self.fx_id):
            if id_:
                self.okno.after_cancel(id_)
        self.smycka_id = self.menu_id = self.fx_id = None
        self.castice = []
        self.plovouci = []
        self.tlacitka.clear()
        self.platno.delete("all")
        self.platno.config(cursor="")

    def vytvor_tlacitko(self, text, command, y, barva="lime"):
        tl = Tlacitko(self.platno, SIRKA // 2, y, text, command, barva)
        self.tlacitka.append(tl)
        return tl

    # ---------------------------------------------------------------- menu
    def menu_okno(self):
        self.vycisti_scenu()
        self.stav = "menu"
        self.priprav_animaci_menu()

        # titulek se stínem; hlavní vrstva jemně pulzuje (viz menu_tick)
        font = ("Segoe Print", 60, "bold")
        self.platno.create_text(SIRKA // 2 + 4, VYSKA // 4 + 4, text="SNAKE",
                                fill="#003300", font=font)
        self.menu_titulek = self.platno.create_text(SIRKA // 2, VYSKA // 4,
                                                    text="SNAKE", fill="lime", font=font)

        self.vytvor_tlacitko("Play", self.start_hry, VYSKA // 2 - 20)
        self.tl_rezim = self.vytvor_tlacitko(self.text_rezimu(), self.prepni_rezim,
                                             VYSKA // 2 + 50, self.barva_rezimu())
        self.vytvor_tlacitko("Quit", self.okno.destroy, VYSKA // 2 + 120, "gray70")

        self.platno.create_text(SIRKA // 2, VYSKA - 30,
                                text="Move: arrows / WASD     Pause: P / Space",
                                fill="gray50", font=("Franklin Gothic", 11))
        self.zobraz_highscore_menu()
        self.menu_tick()   # spustí animaci, až když existuje titulek

    def text_rezimu(self):
        return "Walls: WRAP" if self.pruchozi else "Walls: DEADLY"

    def barva_rezimu(self):
        return "#4fd3ff" if self.pruchozi else "#ff8c42"

    def prepni_rezim(self):
        self.pruchozi = not self.pruchozi
        barva = self.barva_rezimu()
        self.tl_rezim.nastav(text=self.text_rezimu(), barva=barva)
        self.zobraz_highscore_menu()

    def zobraz_highscore_menu(self):
        self.platno.delete("hs")
        self.platno.create_text(SIRKA // 2, VYSKA - 62,
                                text=f"HIGHSCORE: {self.highscore[self.rezim]}",
                                fill="yellow", font=("Franklin Gothic", 16, "bold"),
                                tags="hs")

    # ------------------------------------------------- animace na pozadí menu
    def priprav_animaci_menu(self):
        # hvězdy ve třech vrstvách (pomalé a tmavé vzadu, rychlé a světlejší vpředu)
        vrstvy = {0.3: ("gray20", 1), 0.6: ("gray35", 1), 1.0: ("gray50", 2)}
        self.hvezdy = []
        for _ in range(60):
            rychlost = random.choice(list(vrstvy))
            barva, r = vrstvy[rychlost]
            x, y = random.randint(0, SIRKA), random.randint(0, VYSKA)
            id_ = self.platno.create_oval(x, y, x + r, y + r, fill=barva, outline="")
            self.hvezdy.append((id_, rychlost, r))

        # dekorativní had, který leze dokola po obdélníku a loví jablka
        c0, c1, r0, r1 = 1, SLOUPCE - 2, 1, 21
        cesta = [(c, r0) for c in range(c0, c1 + 1)]
        cesta += [(c1, r) for r in range(r0 + 1, r1 + 1)]
        cesta += [(c, r1) for c in range(c1 - 1, c0 - 1, -1)]
        cesta += [(c0, r) for r in range(r1 - 1, r0, -1)]
        self.menu_cesta = cesta
        self.menu_hlava = 20
        self.menu_delka = 6
        self.menu_jablko = (self.menu_hlava + 30) % len(cesta)
        self.menu_takt = 0

    def menu_tick(self):
        self.menu_takt += 1

        for id_, rychlost, r in self.hvezdy:
            x, y = self.platno.coords(id_)[:2]
            y += rychlost
            if y > VYSKA:
                y, x = -r, random.randint(0, SIRKA)
            self.platno.coords(id_, x, y, x + r, y + r)

        g = int(215 + 40 * math.sin(self.menu_takt / 12))
        self.platno.itemconfig(self.menu_titulek, fill=f"#00{g:02x}00")

        if self.menu_takt % 2 == 0:
            self.posun_menu_hada()

        self.menu_id = self.okno.after(50, self.menu_tick)

    def posun_menu_hada(self):
        n = len(self.menu_cesta)
        self.menu_hlava = (self.menu_hlava + 1) % n
        if self.menu_hlava == self.menu_jablko:
            self.menu_delka = min(self.menu_delka + 1, 18)
            self.menu_jablko = (self.menu_hlava + random.randint(25, 50)) % n

        self.platno.delete("hadmenu")
        x, y = self.pix(self.menu_cesta[self.menu_jablko])
        v = VELIKOST_BUNKY
        self.platno.create_oval(x + 3, y + 3, x + v - 3, y + v - 3, fill="red",
                                outline="#880000", tags="hadmenu")
        self.platno.create_oval(x + 6, y + 6, x + 9, y + 9, fill="#ff9999",
                                outline="", tags="hadmenu")

        telo = [self.menu_cesta[(self.menu_hlava - i) % n] for i in range(self.menu_delka)]
        pred = self.menu_cesta[(self.menu_hlava - 1) % n]
        smer = (telo[0][0] - pred[0], telo[0][1] - pred[1])
        self.nakresli_hada(telo, smer, "hadmenu", (self.menu_takt // 6) % 2 == 0)

    # ---------------------------------------------------------------- hra
    def start_hry(self):
        self.vycisti_scenu()
        self.had = [(6, 5), (5, 5), (4, 5)]      # hlava je první
        self.smer = (1, 0)
        self.fronta = deque()                    # buffer stisknutých směrů
        self.skore = 0
        self.jidlo = None
        self.bonus = None
        self.bonus_zbyva = 0
        self.blikajici_skore = 0
        self.takt = 0
        self.stav = "hra"

        self.vytvor_jidlo()
        self.kresli_pozadi()
        self.kresli()
        self.smycka_id = self.okno.after(self.rychlost(), self.pohyb)

    def rychlost(self):
        return max(MIN_RYCHLOST, ZAKLADNI_RYCHLOST - ZRYCHLENI_NA_BOD * self.skore)

    def volne_bunky(self):
        vsechny = {(c, r) for c in range(SLOUPCE) for r in range(RADKY)}
        vsechny -= set(self.had)
        vsechny.discard(self.jidlo)
        vsechny.discard(self.bonus)
        return list(vsechny)

    def vytvor_jidlo(self):
        volne = self.volne_bunky()
        if not volne:
            return False
        self.jidlo = random.choice(volne)
        return True

    def vytvor_bonus(self):
        volne = self.volne_bunky()
        if volne:
            self.bonus = random.choice(volne)
            self.bonus_zbyva = BONUS_DOBA

    def zmen_smer(self, novy):
        posledni = self.fronta[-1] if self.fronta else self.smer
        if novy == posledni or novy == (-posledni[0], -posledni[1]):
            return
        if len(self.fronta) < 2:
            self.fronta.append(novy)

    def pohyb(self):
        if self.stav != "hra":
            return

        self.takt += 1
        if self.fronta:
            self.smer = self.fronta.popleft()

        hx, hy = self.had[0]
        nx, ny = hx + self.smer[0], hy + self.smer[1]

        if self.pruchozi:
            nx %= SLOUPCE
            ny %= RADKY
        elif not (0 <= nx < SLOUPCE and 0 <= ny < RADKY):
            self.konec_hry()
            return

        nova = (nx, ny)
        snedl_jidlo = nova == self.jidlo
        snedl_bonus = self.bonus is not None and nova == self.bonus
        roste = snedl_jidlo or snedl_bonus

        # ocas se při normálním kroku uvolní, takže do něj hlava smí vjet
        telo = self.had if roste else self.had[:-1]
        if nova in telo:
            self.konec_hry()
            return

        self.had.insert(0, nova)
        if not roste:
            self.had.pop()

        if snedl_jidlo:
            self.skore += 1
            self.blikajici_skore = 5
            self.efekt(nova, "#ff4444", "+1")
            if not self.vytvor_jidlo():
                self.konec_hry(vyhra=True)
                return
            if self.skore % BONUS_KAZDYCH == 0 and self.bonus is None:
                self.vytvor_bonus()
        elif snedl_bonus:
            self.skore += BONUS_BODY
            self.blikajici_skore = 5
            self.efekt(nova, "gold", f"+{BONUS_BODY}")
            self.bonus = None

        if self.bonus is not None:
            self.bonus_zbyva -= 1
            if self.bonus_zbyva <= 0:
                self.bonus = None

        self.highscore[self.rezim] = max(self.highscore[self.rezim], self.skore)

        self.kresli()
        self.smycka_id = self.okno.after(self.rychlost(), self.pohyb)

    # ------------------------------------------------------------- kreslení
    def pix(self, bunka):
        c, r = bunka
        return PADDING + c * VELIKOST_BUNKY, HORNI_OKRAJ + r * VELIKOST_BUNKY

    def kresli_pozadi(self):
        """Pozadí se kreslí jen jednou: šachovnice, rámeček a popisky HUD."""
        v = VELIKOST_BUNKY
        x0, y0 = PADDING, HORNI_OKRAJ
        x1 = PADDING + SLOUPCE * v
        y1 = HORNI_OKRAJ + RADKY * v

        for c in range(SLOUPCE):
            for r in range(RADKY):
                x, y = self.pix((c, r))
                barva = "#0b140b" if (c + r) % 2 == 0 else "#0e190e"
                self.platno.create_rectangle(x, y, x + v, y + v, fill=barva,
                                             outline="", tags="mrizka")

        if self.pruchozi:
            zare, ram, kw = "#0b3a4a", "#4fd3ff", {"dash": (6, 4)}
        else:
            zare, ram, kw = "#0a3d0a", "lime", {}
        self.platno.create_rectangle(x0 - 3, y0 - 3, x1 + 3, y1 + 3, outline=zare,
                                     width=3, tags="mrizka")
        self.platno.create_rectangle(x0, y0, x1, y1, outline=ram, width=2,
                                     tags="mrizka", **kw)

        popisek = ("Franklin Gothic", 9, "bold")
        self.platno.create_text(PADDING + 2, 12, text="SCORE", fill="gray50",
                                font=popisek, anchor="w", tags="mrizka")
        self.platno.create_text(SIRKA - PADDING - 2, 12, text="BEST", fill="gray50",
                                font=popisek, anchor="e", tags="mrizka")
        self.platno.create_text(SIRKA // 2, 14, text=self.text_rezimu().upper(),
                                fill=self.barva_rezimu(),
                                font=("Franklin Gothic", 10, "bold"), tags="mrizka")

    def kresli(self):
        self.platno.delete("dyn")
        v = VELIKOST_BUNKY
        puls = 3 if (self.takt // 2) % 2 == 0 else 2   # jablko jemně "dýchá"

        # jablko: tmavá záře, tělo, odlesk, stopka a lísteček
        if self.jidlo:
            x, y = self.pix(self.jidlo)
            cx = x + v / 2
            self.platno.create_oval(x, y, x + v, y + v, fill="#2a0808", outline="",
                                    tags="dyn")
            self.platno.create_oval(x + puls, y + puls + 1, x + v - puls, y + v - puls,
                                    fill="#e02424", outline="#7a0000", tags="dyn")
            self.platno.create_oval(x + 6, y + 7, x + 9, y + 10, fill="#ff9a9a",
                                    outline="", tags="dyn")
            self.platno.create_line(cx, y + puls + 1, cx + 2, y + 1, fill="#8b5a2b",
                                    width=2, tags="dyn")
            self.platno.create_oval(cx + 1, y + 1, cx + 7, y + 5, fill="#3ddc3d",
                                    outline="", tags="dyn")

        # bonus (na konci bliká)
        if self.bonus and not (self.bonus_zbyva < 15 and self.bonus_zbyva % 2):
            x, y = self.pix(self.bonus)
            self.platno.create_oval(x - 1, y - 1, x + v + 1, y + v + 1, fill="#2e2600",
                                    outline="", tags="dyn")
            self.platno.create_oval(x + 1, y + 1, x + v - 1, y + v - 1,
                                    fill="gold", outline="orange", width=2, tags="dyn")
            self.platno.create_text(x + v // 2, y + v // 2, text="+3",
                                    fill="black", font=("Franklin Gothic", 8, "bold"),
                                    tags="dyn")

        self.nakresli_hada(self.had, self.smer, "dyn", (self.takt % 6) < 3)

        # HUD: popisky jsou v pozadí, tady jen hodnoty
        barva = "yellow" if self.blikajici_skore > 0 else "white"
        if self.blikajici_skore > 0:
            self.blikajici_skore -= 1
        font = ("Franklin Gothic", 20, "bold")
        self.platno.create_text(PADDING + 2, 33, text=str(self.skore), fill=barva,
                                font=font, anchor="w", tags="dyn")
        self.platno.create_text(SIRKA - PADDING - 2, 33,
                                text=str(self.highscore[self.rezim]), fill="gold",
                                font=font, anchor="e", tags="dyn")

        # zbývající čas bonusu
        if self.bonus:
            sirka = 100
            bx = SIRKA // 2 - sirka // 2
            self.platno.create_rectangle(bx, 34, bx + sirka, 40, fill="#222222",
                                         outline="", tags="dyn")
            self.platno.create_rectangle(bx, 34, bx + sirka * self.bonus_zbyva / BONUS_DOBA,
                                         40, fill="gold", outline="", tags="dyn")

        self.platno.tag_raise("fx")

    def nakresli_hada(self, telo, smer, tag, jazyk=False):
        """Souvislé tělo, které se ke konci zužuje; hlava s očima a jazykem.
        telo[0] je hlava."""
        v = VELIKOST_BUNKY
        n = len(telo)
        stredy = []
        for bunka in telo:
            x, y = self.pix(bunka)
            stredy.append((x + v / 2, y + v / 2))

        def tloustka(idx):
            if idx == 0:
                return v
            return v - 2 - 5 * min(idx, 10) / 10

        def zelena(idx):
            return int(255 - 140 * idx / max(1, n - 1))

        dx, dy = smer
        px, py = -dy, dx   # kolmice ke směru pohybu

        if jazyk:   # jazyk se kreslí první, aby vycházel zpod hlavy
            hx, hy = stredy[0]
            kx, ky = hx + dx * 16, hy + dy * 16
            self.platno.create_line(hx + dx * 9, hy + dy * 9, kx, ky,
                                    fill="#ff3355", width=2, tags=tag)
            for z in (-1, 1):
                self.platno.create_line(kx, ky, kx + dx * 3 + px * 3 * z,
                                        ky + dy * 3 + py * 3 * z,
                                        fill="#ff3355", width=2, tags=tag)

        for idx in range(n - 1, -1, -1):
            cx, cy = stredy[idx]
            g = zelena(idx)
            barva = f"#00{g:02x}00"
            if idx < n - 1:   # spojka s následujícím článkem (ne přes okraj při průchodu)
                ox, oy = stredy[idx + 1]
                if abs(ox - cx) + abs(oy - cy) <= v + 0.5:
                    self.platno.create_line(ox, oy, cx, cy, fill=f"#00{zelena(idx + 1):02x}00",
                                            width=tloustka(idx + 1), capstyle="round",
                                            tags=tag)
            r = tloustka(idx) / 2
            self.platno.create_oval(cx - r, cy - r, cx + r, cy + r, fill=barva,
                                    outline="#004400" if idx == 0 else "", tags=tag)
            if idx > 0:   # světlejší "šupina" uprostřed článku
                self.platno.create_oval(cx - 2, cy - 2, cx + 2, cy + 2,
                                        fill=f"#14{min(255, g + 30):02x}14", outline="",
                                        tags=tag)

        cx, cy = stredy[0]
        for z in (-1, 1):
            ex = cx + dx * 4 + px * 4 * z
            ey = cy + dy * 4 + py * 4 * z
            self.platno.create_oval(ex - 2.5, ey - 2.5, ex + 2.5, ey + 2.5,
                                    fill="white", outline="", tags=tag)
            self.platno.create_oval(ex - 1, ey - 1, ex + 1, ey + 1,
                                    fill="black", outline="", tags=tag)

    # ------------------------------------------------ efekty při snězení jídla
    def efekt(self, bunka, barva, text):
        """Výbuch částic a vznášející se text v místě snězeného jídla."""
        x, y = self.pix(bunka)
        cx, cy = x + VELIKOST_BUNKY / 2, y + VELIKOST_BUNKY / 2
        for _ in range(10):
            uhel = random.uniform(0, 2 * math.pi)
            sila = random.uniform(1.5, 4)
            self.castice.append([cx, cy, math.cos(uhel) * sila, math.sin(uhel) * sila,
                                 random.randint(8, 14), barva])
        self.plovouci.append([cx, cy - 8, text, 18, barva])
        if self.fx_id is None:
            self.fx_tick()

    def fx_tick(self):
        self.platno.delete("fx")
        zive = []
        for c in self.castice:
            c[0] += c[2]
            c[1] += c[3]
            c[2] *= 0.9
            c[3] *= 0.9
            c[4] -= 1
            if c[4] > 0:
                r = 1 + c[4] / 5
                self.platno.create_oval(c[0] - r, c[1] - r, c[0] + r, c[1] + r,
                                        fill=c[5], outline="", tags="fx")
                zive.append(c)
        self.castice = zive

        zive = []
        for t in self.plovouci:
            t[1] -= 1.5
            t[3] -= 1
            if t[3] > 0:
                self.platno.create_text(t[0], t[1], text=t[2], fill=t[4],
                                        font=("Franklin Gothic", 12, "bold"), tags="fx")
                zive.append(t)
        self.plovouci = zive

        if self.castice or self.plovouci:
            self.fx_id = self.okno.after(30, self.fx_tick)
        else:
            self.fx_id = None

    def zrus_efekty(self):
        if self.fx_id:
            self.okno.after_cancel(self.fx_id)
        self.fx_id = None
        self.castice = []
        self.plovouci = []
        self.platno.delete("fx")

    # ---------------------------------------------------- pauza a konec hry
    def pauza(self):
        if self.stav == "hra":
            self.stav = "pauza"
            if self.smycka_id:
                self.okno.after_cancel(self.smycka_id)
                self.smycka_id = None
            self.kresli()
            self.platno.create_rectangle(0, 0, SIRKA, VYSKA, fill="black",
                                         stipple="gray50", tags="dyn")
            self.platno.create_text(SIRKA // 2, VYSKA // 2 - 20, text="PAUSED",
                                    fill="white", font=("Franklin Gothic", 40, "bold"),
                                    tags="dyn")
            self.platno.create_text(SIRKA // 2, VYSKA // 2 + 30,
                                    text="P / Space = resume    R = restart    Esc = menu",
                                    fill="gray70", font=("Franklin Gothic", 12),
                                    tags="dyn")
        elif self.stav == "pauza":
            self.stav = "hra"
            self.kresli()
            self.smycka_id = self.okno.after(self.rychlost(), self.pohyb)

    def konec_hry(self, vyhra=False):
        self.stav = "konec"
        if self.smycka_id:
            self.okno.after_cancel(self.smycka_id)
            self.smycka_id = None

        self.zrus_efekty()
        nove_rekord = self.skore > 0 and self.skore >= self.highscore[self.rezim]
        # highscore se průběžně aktualizuje, takže uložíme vždy
        self.uloz_highscore()

        self.kresli()
        self.platno.create_rectangle(0, 0, SIRKA, VYSKA, fill="black",
                                     stipple="gray50")
        nadpis = "YOU WIN!" if vyhra else "GAME OVER"
        barva = "lime" if vyhra else "red"
        self.platno.create_text(SIRKA // 2, VYSKA // 4, text=nadpis, fill=barva,
                                font=("Franklin Gothic", 40, "bold"))
        self.platno.create_text(SIRKA // 2, VYSKA // 4 + 60,
                                text=f"YOUR SCORE: {self.skore}", fill=barva,
                                font=("Franklin Gothic", 20))
        if nove_rekord:
            self.platno.create_text(SIRKA // 2, VYSKA // 4 + 100,
                                    text="NEW HIGHSCORE!", fill="yellow",
                                    font=("Franklin Gothic", 16, "bold"))

        self.vytvor_tlacitko("Restart", self.start_hry, VYSKA // 2 + 20, barva)
        self.vytvor_tlacitko("Menu", self.menu_okno, VYSKA // 2 + 90, barva)

    # -------------------------------------------------------------- klávesy
    def klavesa(self, event):
        k = event.keysym.lower()

        if self.stav == "hra":
            if k in SMERY:
                self.zmen_smer(SMERY[k])
            elif k in ("p", "space", "escape"):
                self.pauza()

        elif self.stav == "pauza":
            if k in ("p", "space"):
                self.pauza()
            elif k == "r":
                self.start_hry()
            elif k == "escape":
                self.uloz_highscore()
                self.menu_okno()

        elif self.stav == "konec":
            if k in ("r", "return", "space"):
                self.start_hry()
            elif k in ("escape", "m"):
                self.menu_okno()

        elif self.stav == "menu":
            if k in ("return", "space"):
                self.start_hry()
            elif k == "escape":
                self.okno.destroy()


def tmavy_titulek(okno):
    """Tmavý horní pruh okna (Windows 10 20H1+ a Windows 11)."""
    try:
        okno.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(okno.winfo_id())
        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute

        # tmavý režim titulku: atribut 20 (novější buildy), 19 (starší Win 10)
        zapnuto = ctypes.c_int(1)
        for atribut in (20, 19):
            if dwm(hwnd, atribut, ctypes.byref(zapnuto), ctypes.sizeof(zapnuto)) == 0:
                break
    except Exception:
        pass   # mimo Windows nebo na starém systému se nic nestane


if __name__ == "__main__":
    okno = tk.Tk()
    okno.withdraw()   # schováme okno, ať při změně titulku nebliká
    try:
        ikona_slozka = getattr(sys, "_MEIPASS", SLOZKA)
        okno.iconbitmap(os.path.join(ikona_slozka, "Snake.ico"))
    except Exception:
        pass   # bez ikony hra poběží taky
    SnakeGame(okno)
    tmavy_titulek(okno)
    okno.deiconify()
    okno.mainloop()