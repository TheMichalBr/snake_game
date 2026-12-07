import tkinter as tk
import random
import json
import os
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

SLOZKA = os.path.dirname(os.path.abspath(__file__))
SOUBOR_SKORE = os.path.join(SLOZKA, "snake_highscore.json")

SMERY = {
    "up": (0, -1), "w": (0, -1),
    "down": (0, 1), "s": (0, 1),
    "left": (-1, 0), "a": (-1, 0),
    "right": (1, 0), "d": (1, 0),
}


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
        for id_ in (self.smycka_id, self.menu_id):
            if id_:
                self.okno.after_cancel(id_)
        self.smycka_id = self.menu_id = None
        for tl in self.tlacitka:
            tl.destroy()
        self.tlacitka.clear()
        self.platno.delete("all")

    def vytvor_tlacitko(self, text, command, y, barva="lime"):
        btn = tk.Button(
            self.okno, text=text, font=("Franklin Gothic", 18, "bold"),
            bg="#111111", fg=barva, activebackground="#222222",
            activeforeground="white", command=command, relief="flat",
            highlightthickness=0, takefocus=0, cursor="hand2",
        )
        self.platno.create_window(SIRKA // 2, y, window=btn, width=220, height=50)
        self.tlacitka.append(btn)
        return btn

    # ---------------------------------------------------------------- menu
    def menu_okno(self):
        self.vycisti_scenu()
        self.stav = "menu"
        self.animace_menu()

        self.platno.create_text(SIRKA // 2, VYSKA // 4, text="SNAKE", fill="lime",
                                font=("Segoe Print", 60, "bold"))
        self.vytvor_tlacitko("Play", self.start_hry, VYSKA // 2 - 20)
        self.tl_rezim = self.vytvor_tlacitko(self.text_rezimu(), self.prepni_rezim,
                                             VYSKA // 2 + 50)
        self.vytvor_tlacitko("Quit", self.okno.destroy, VYSKA // 2 + 120)

        self.platno.create_text(SIRKA // 2, VYSKA - 50,
                                text="Move: arrows / WASD     Pause: P / Space",
                                fill="gray50", font=("Franklin Gothic", 11))
        self.zobraz_highscore_menu()

    def text_rezimu(self):
        return "Walls: WRAP" if self.pruchozi else "Walls: DEADLY"

    def prepni_rezim(self):
        self.pruchozi = not self.pruchozi
        self.tl_rezim.config(text=self.text_rezimu())
        self.zobraz_highscore_menu()

    def zobraz_highscore_menu(self):
        self.platno.delete("hs")
        self.platno.create_text(SIRKA // 2, VYSKA - 25,
                                text=f"HIGHSCORE: {self.highscore[self.rezim]}",
                                fill="yellow", font=("Franklin Gothic", 14, "bold"),
                                tags="hs")

    def animace_menu(self):
        self.platno.delete("animace")
        for _ in range(50):
            x = random.randint(0, SIRKA)
            y = random.randint(0, VYSKA)
            r = random.randint(1, 2)
            self.platno.create_oval(x, y, x + r, y + r, fill="gray30",
                                    outline="", tags="animace")
        self.platno.tag_lower("animace")
        self.menu_id = self.okno.after(150, self.animace_menu)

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
            if not self.vytvor_jidlo():
                self.konec_hry(vyhra=True)
                return
            if self.skore % BONUS_KAZDYCH == 0 and self.bonus is None:
                self.vytvor_bonus()
        elif snedl_bonus:
            self.skore += BONUS_BODY
            self.blikajici_skore = 5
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
        """Mřížka se kreslí jen jednou, ne při každém kroku."""
        x0, y0 = PADDING, HORNI_OKRAJ
        x1 = PADDING + SLOUPCE * VELIKOST_BUNKY
        y1 = HORNI_OKRAJ + RADKY * VELIKOST_BUNKY
        for c in range(SLOUPCE + 1):
            x = x0 + c * VELIKOST_BUNKY
            self.platno.create_line(x, y0, x, y1, fill="gray20", tags="mrizka")
        for r in range(RADKY + 1):
            y = y0 + r * VELIKOST_BUNKY
            self.platno.create_line(x0, y, x1, y, fill="gray20", tags="mrizka")
        if self.pruchozi:
            self.platno.create_rectangle(x0, y0, x1, y1, outline="gray40",
                                         dash=(4, 4), tags="mrizka")
        else:
            self.platno.create_rectangle(x0, y0, x1, y1, outline="lime",
                                         width=2, tags="mrizka")

    def kresli(self):
        self.platno.delete("dyn")
        v = VELIKOST_BUNKY

        # jídlo
        if self.jidlo:
            x, y = self.pix(self.jidlo)
            self.platno.create_oval(x + 3, y + 3, x + v - 3, y + v - 3,
                                    fill="red", outline="#880000", tags="dyn")
            self.platno.create_oval(x + 6, y + 6, x + 9, y + 9,
                                    fill="#ff9999", outline="", tags="dyn")

        # bonus (na konci bliká)
        if self.bonus and not (self.bonus_zbyva < 15 and self.bonus_zbyva % 2):
            x, y = self.pix(self.bonus)
            self.platno.create_oval(x + 1, y + 1, x + v - 1, y + v - 1,
                                    fill="gold", outline="orange", width=2, tags="dyn")
            self.platno.create_text(x + v // 2, y + v // 2, text="+3",
                                    fill="black", font=("Franklin Gothic", 8, "bold"),
                                    tags="dyn")

        # had – tělo s barevným přechodem, hlava s očima
        n = len(self.had)
        for idx in range(n - 1, -1, -1):
            x, y = self.pix(self.had[idx])
            t = idx / max(1, n - 1)
            zelena = int(255 - t * 140)
            self.platno.create_oval(x + 1, y + 1, x + v - 1, y + v - 1,
                                    fill=f"#00{zelena:02x}00", outline="black",
                                    tags="dyn")
        self.kresli_oci()

        # HUD
        barva = "yellow" if self.blikajici_skore > 0 else "white"
        if self.blikajici_skore > 0:
            self.blikajici_skore -= 1
        font = ("Franklin Gothic", 16, "bold")
        self.platno.create_text(PADDING, HORNI_OKRAJ // 2, text=f"SCORE: {self.skore}",
                                fill=barva, font=font, anchor="w", tags="dyn")
        self.platno.create_text(SIRKA - PADDING, HORNI_OKRAJ // 2,
                                text=f"HIGHSCORE: {self.highscore[self.rezim]}",
                                fill="white", font=font, anchor="e", tags="dyn")

    def kresli_oci(self):
        x, y = self.pix(self.had[0])
        cx, cy = x + VELIKOST_BUNKY / 2, y + VELIKOST_BUNKY / 2
        dx, dy = self.smer
        px, py = -dy, dx   # kolmice ke směru pohybu
        for znamenko in (-1, 1):
            ex = cx + dx * 4 + px * 4 * znamenko
            ey = cy + dy * 4 + py * 4 * znamenko
            self.platno.create_oval(ex - 2.5, ey - 2.5, ex + 2.5, ey + 2.5,
                                    fill="white", outline="", tags="dyn")
            self.platno.create_oval(ex - 1, ey - 1, ex + 1, ey + 1,
                                    fill="black", outline="", tags="dyn")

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
        okno.iconbitmap(os.path.join(SLOZKA, "snake.ico"))
    except Exception:
        pass   # bez ikony hra poběží taky
    SnakeGame(okno)
    tmavy_titulek(okno)
    okno.deiconify()
    okno.mainloop()