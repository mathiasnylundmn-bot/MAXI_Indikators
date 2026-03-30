import pandas as pd
import numpy as np
import yfinance as yf
import socket
import time

# ============================================================
# KONFIG
# ============================================================
EXCEL_FILE = r"C:\\Users\\mnylund\\OneDrive - Den norske legeforening\\Documents\\Python\\Excelfiles\\Nordnet_ETF.xlsx"
SHEET = "Ticker"
COL = "Ticker"
OUTPUT_FILE = "MAXI_indikator.csv"

SUFFIXES = [".DE", ".OL", ""]
PERIOD = "2y"
INTERVAL = "1d"

# Set Yahoo Finance timeout
socket.setdefaulttimeout(5)


# ============================================================
# UNIVERSAL FLOAT SANITIZER
# ============================================================
def to_float(x):
    """Konverter ALT til float. Returner None hvis ikke mulig."""
    if x is None:
        return None

    if isinstance(x, pd.Series):
        return to_float(x.iloc[-1])

    if isinstance(x, pd.DataFrame):
        return to_float(x.iloc[-1, -1])

    if isinstance(x, np.ndarray):
        try:
            return float(np.ravel(x)[-1])
        except:
            return None

    try:
        return float(x)
    except:
        return None


# ============================================================
# HENT TICKERE
# ============================================================
tickers = (
    pd.read_excel(EXCEL_FILE, sheet_name=SHEET)[COL]
    .dropna()
    .astype(str)
    .str.upper()
    .unique()
)


# ============================================================
# SUFFIKS-SJEKK
# ============================================================
def get_valid_ticker(t):
    for s in SUFFIXES:
        test = t + s
        try:
            df = yf.download(test, period="5d", interval="1d", progress=False)
            if not df.empty:
                print(f"✔ OK ticker: {test}")
                return test
        except:
            pass
    print(f"❌ Ingen ticker funnet for {t}")
    return None


# ============================================================
# INDIKATORER – ALLE RETURNERER FLOAT ELLER NONE
# ============================================================

def ind_sma(close, w):
    return to_float(close.rolling(w).mean())

def ind_ema(close, w=21):
    return to_float(close.ewm(span=w).mean())

def ind_macd_hist(close):
    ema12 = close.ewm(span=12).mean()
    ema26 = close.ewm(span=26).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9).mean()
    hist = macd - signal
    return to_float(hist)

def ind_rsi(close, w=14):
    delta = close.diff()
    up = delta.where(delta > 0, 0)
    down = -delta.where(delta < 0, 0)
    rs = up.rolling(w).mean() / down.rolling(w).mean()
    rsi = 100 - (100 / (1 + rs))
    return to_float(rsi)

def ind_stoch(df):
    low = df["Low"].rolling(14).min()
    high = df["High"].rolling(14).max()
    K = 100 * (df["Close"] - low) / (high - low)
    D = K.rolling(3).mean()
    return to_float(K), to_float(D)

def ind_williams(df):
    high = df["High"].rolling(14).max()
    low = df["Low"].rolling(14).min()
    wr = -100 * (high - df["Close"]) / (high - low)
    return to_float(wr)

def ind_cci(df):
    tp = (df["High"] + df["Low"] + df["Close"]) / 3
    sma = tp.rolling(20).mean()
    mad = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())))
    cci = (tp - sma) / (0.015 * mad)
    return to_float(cci)

def ind_momentum(close):
    if len(close) < 11:
        return None
    return to_float(close.iloc[-1] - close.iloc[-10])

def ind_roc(close):
    if len(close) < 13:
        return None
    return to_float(close.pct_change(12))

def ind_atr(df, w=14):
    """ATR uten combine() – alltid stabil."""
    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift()).abs()
    lc = (df["Low"] - df["Close"].shift()).abs()

    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    atr = tr.rolling(w).mean()
    return to_float(atr)

def ind_atr_avg(df):
    """ATR20 SMA uten 2D-array-problemer."""
    hl = df["High"] - df["Low"]
    atr14 = hl.rolling(14).mean()
    atr20 = atr14.rolling(20).mean()

    if isinstance(atr20, pd.DataFrame):
        atr20 = atr20.squeeze()

    return to_float(atr20)


# ============================================================
# SIGNALFUNKSJONER
# ============================================================
def sig_sma(close):
    s20, s50 = ind_sma(close,20), ind_sma(close,50)
    if s20 is None or s50 is None: return "HOLD"
    return "BUY" if s20 > s50 else "SELL" if s20 < s50 else "HOLD"

def sig_ema(close):
    e, lastc = ind_ema(close), to_float(close.iloc[-1])
    if e is None or lastc is None: return "HOLD"
    return "BUY" if lastc > e else "SELL" if lastc < e else "HOLD"

def sig_macd(close):
    h = ind_macd_hist(close)
    if h is None: return "HOLD"
    return "BUY" if h > 0 else "SELL" if h < 0 else "HOLD"

def sig_rsi(close):
    r = ind_rsi(close)
    if r is None: return "HOLD"
    return "BUY" if r < 30 else "SELL" if r > 70 else "HOLD"

def sig_stoch(df):
    k, d = ind_stoch(df)
    if k is None or d is None: return "HOLD"
    return "BUY" if k < 20 and d < 20 else "SELL" if k > 80 and d > 80 else "HOLD"

def sig_will(df):
    w = ind_williams(df)
    if w is None: return "HOLD"
    return "BUY" if w < -80 else "SELL" if w > -20 else "HOLD"

def sig_cci(df):
    c = ind_cci(df)
    if c is None: return "HOLD"
    return "BUY" if c < -100 else "SELL" if c > 100 else "HOLD"

def sig_momentum(close):
    m = ind_momentum(close)
    if m is None: return "HOLD"
    return "BUY" if m > 0 else "SELL" if m < 0 else "HOLD"

def sig_vol(df):
    a, avg = ind_atr(df), ind_atr_avg(df)
    if a is None or avg is None: return "HOLD"
    return "SELL" if a > avg else "HOLD"

def sig_roc(close):
    r = ind_roc(close)
    if r is None: return "HOLD"
    return "BUY" if r > 0 else "SELL" if r < 0 else "HOLD"


# ============================================================
# SUPERSIGNAL
# ============================================================
def combine(signals):
    score = sum(1 if s=="BUY" else -1 if s=="SELL" else 0 for s in signals)
    if score >= 4: return "SUPER BUY"
    if score <= -4: return "SUPER SELL"
    return "SUPER HOLD"


# ============================================================
# KJØRING
# ============================================================
rows = []
total = len(tickers)
count = 0

for t in tickers:
    count += 1
    print(f"\n({count}/{total}) Henter: {t}")

    rt = get_valid_ticker(t)
    if rt is None:
        continue

    try:
        df = yf.download(rt, period=PERIOD, interval=INTERVAL, progress=False, timeout=5)
    except:
        print(f"⚠️ Timeout: hopper over {rt}")
        continue

    if df.empty:
        print(f"⚠️ Ingen data: {rt}")
        continue

    close = df["Close"]

    signals = [
        sig_sma(close),
        sig_ema(close),
        sig_macd(close),
        sig_rsi(close),
        sig_stoch(df),
        sig_will(df),
        sig_cci(df),
        sig_momentum(close),
        sig_vol(df),
        sig_roc(close),
    ]

    rows.append([rt] + signals + [combine(signals)])


# ============================================================
# LAGRE CSV
# ============================================================
cols = [
    "Ticker","SMA","EMA","MACD","RSI","STOCH","WILLIAMS",
    "CCI","MOMENTUM","VOLATILITY","ROC","SUPERSIGNAL"
]

pd.DataFrame(rows, columns=cols).to_csv(
    OUTPUT_FILE, sep=";", index=False, encoding="utf-8"
)

print("\n✔ FERDIG! Lagret:", OUTPUT_FILE)
