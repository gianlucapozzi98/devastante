"""Ritocco delle foto dei prodotti: inquadratura/prospettiva, bilanciamento del bianco,
esposizione, contrasto, rumore, nitidezza. Nessun elemento aggiunto o tolto dal cibo.

Registro di come sono state lavorate le foto in assets/foto (vedi IMMAGINI.md). Tagli e angoli
sono misurati sugli scatti originali (2000x1500 e 768x1024), che non sono nel repository.

Uso: pip install opencv-python-headless numpy
     python3 scripts/foto/ritocco.py <cartella con teglie-orig.jpg, tranci-orig.jpg, rossa-bianca-orig.jpg, mezza-mezza-orig.jpg>
Scrive <nome>.jpg e <nome>-confronto.jpg (prima/dopo) nella stessa cartella."""
import sys
import cv2
import numpy as np


def bilancia(img, rif_rgb, forza=0.8, caldo=0.025):
    rif = np.array(rif_rgb[::-1], float)  # BGR
    g = rif.mean() / rif
    g = 1 + forza * (g - 1)
    g *= np.array([1 - caldo, 1.0, 1 + caldo])  # un filo più caldo
    return img * g


def esposizione(img, basso=0.4, alto=99.6, nero=4, bianco=247):
    lum = img.mean(2)
    lo, hi = np.percentile(lum, basso), np.percentile(lum, alto)
    return (img - lo) * (bianco - nero) / (hi - lo) + nero


def curva_s(img, forza=0.12):
    x = np.clip(img / 255, 0, 1)
    smooth = x * x * (3 - 2 * x)
    return (x * (1 - forza) + smooth * forza) * 255


def contrasto_locale(img, clip=1.6, mix=0.35):
    lab = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB)
    L = lab[..., 0]
    L2 = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8, 8)).apply(L)
    lab[..., 0] = np.clip(L * (1 - mix) + L2 * mix, 0, 255).astype(np.uint8)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR).astype(float)


def vivacita(img, quanto=0.12):
    hsv = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(float)
    s = hsv[..., 1] / 255
    hsv[..., 1] = np.clip(s + quanto * s * (1 - s) * 2, 0, 1) * 255  # alza i colori spenti, non quelli già saturi
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(float)


def pulisci_e_nitida(img, rumore=3, raggio=1.1, quanto=0.55):
    u8 = np.clip(img, 0, 255).astype(np.uint8)
    u8 = cv2.fastNlMeansDenoisingColored(u8, None, rumore, rumore, 5, 15)
    blur = cv2.GaussianBlur(u8, (0, 0), raggio)
    return np.clip(cv2.addWeighted(u8, 1 + quanto, blur, -quanto, 0), 0, 255).astype(np.uint8)


TEGLIE_TAGLIO = (410, 190, 1400, 1050)
TRANCI_ANGOLI = np.float32([[8, 316], [1918, 423], [1920, 1037], [45, 1254]])  # angoli del tagliere
TRANCI_W, TRANCI_H = 2300, 868  # proporzioni reali stimate del tagliere, circa 2,65:1


def teglie_geometria(img):
    x, y, w, h = TEGLIE_TAGLIO
    return img[y:y + h, x:x + w]


def tranci_geometria(img, centro=1258):
    Q = np.float32([[0, 0], [TRANCI_W, 0], [TRANCI_W, TRANCI_H], [0, TRANCI_H]])
    M = cv2.getPerspectiveTransform(TRANCI_ANGOLI, Q)
    img = cv2.warpPerspective(img, M, (TRANCI_W, TRANCI_H), flags=cv2.INTER_LANCZOS4)
    h = TRANCI_H - 16
    w = h * 4 // 3
    x = centro - w // 2
    return img[8:8 + h, x:x + w]


def teglie(src):
    img = cv2.imread(src).astype(float)
    img = bilancia(img, (54.5, 51.5, 57.0), forza=0.6, caldo=0.01)  # bordo delle teglie: grigio neutro
    img = teglie_geometria(img)
    img = esposizione(img)
    img = curva_s(img, 0.14)
    img = contrasto_locale(img, 1.5, 0.3)
    img = vivacita(img, 0.04)
    return pulisci_e_nitida(img)


def tranci(src):
    img = tranci_geometria(cv2.imread(src)).astype(float)
    img = bilancia(img, (209.7, 204.9, 196.8), forza=0.8, caldo=0.02)  # bancone bianco
    img = esposizione(img, 0.4, 99.7)
    img = curva_s(img, 0.16)
    img = contrasto_locale(img, 1.6, 0.35)
    img = vivacita(img, 0.12)
    return pulisci_e_nitida(img)


def rossa_bianca_geometria(img):
    return img


def rossa_bianca(src):
    img = cv2.imread(src).astype(float)
    img = bilancia(img, (47.3, 42.9, 45.6), forza=0.2, caldo=0.02)  # bordo delle teglie: grigio neutro
    img = esposizione(img, 0.4, 99.6)
    img = curva_s(img, 0.10)
    img = contrasto_locale(img, 1.4, 0.3)
    img = vivacita(img, 0.05)
    return pulisci_e_nitida(img, rumore=2, raggio=0.9, quanto=0.5)


def mezza_mezza_geometria(img):
    return img[110:110 + 708, 60:60 + 708]  # quadrato: la linea tra le due metà in diagonale, senza la teglia vicina


def mezza_mezza(src):
    img = mezza_mezza_geometria(cv2.imread(src)).astype(float)
    img = bilancia(img, (49.2, 43.7, 44.7), forza=0.3, caldo=0.02)  # bordo della teglia: grigio neutro
    img = esposizione(img, 0.4, 99.5)
    img = curva_s(img, 0.12)
    img = contrasto_locale(img, 1.5, 0.3)
    img = vivacita(img, 0.10)
    return pulisci_e_nitida(img, rumore=2, raggio=0.9, quanto=0.5)


if __name__ == '__main__':
    d = sys.argv[1]
    for nome, f, geo in [('teglie', teglie, teglie_geometria), ('tranci', tranci, tranci_geometria), ('rossa-bianca', rossa_bianca, rossa_bianca_geometria), ('mezza-mezza', mezza_mezza, mezza_mezza_geometria)]:
        out = f(f'{d}/{nome}-orig.jpg')
        cv2.imwrite(f'{d}/{nome}.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 93])
        prima = geo(cv2.imread(f'{d}/{nome}-orig.jpg'))
        s = (700, int(700 * out.shape[0] / out.shape[1]))
        conf = np.hstack([cv2.resize(prima, s, interpolation=cv2.INTER_AREA), cv2.resize(out, s, interpolation=cv2.INTER_AREA)])
        cv2.imwrite(f'{d}/{nome}-confronto.jpg', conf, [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(nome, out.shape)
