import struct
import pandas as pd
import os

TDX_PATH = r"C:\new_tdx"

def read_day_file(code):
    market = "sh" if code.startswith("6") or code == "999999" else "sz"
    fpath = rf"{TDX_PATH}\vipdoc\{market}\lday\{market}{code}.day"
    if not os.path.exists(fpath):
        return None
    rows = []
    with open(fpath, "rb") as f:
        while True:
            buf = f.read(32)
            if len(buf) < 32:
                break
            a = struct.unpack("IIIIIfII", buf)
            date_int = a[0]
            y = date_int // 10000
            m = (date_int % 10000) // 100
            d = date_int % 100
            date_str = f"{y:04d}-{m:02d}-{d:02d}"
            rows.append({
                "date": date_str,
                "open": a[1] / 100.0,
                "high": a[2] / 100.0,
                "low": a[3] / 100.0,
                "close": a[4] / 100.0,
                "amount": a[5],
                "volume": a[6],
            })
    df = pd.DataFrame(rows)
    return df

def read_5min_file(code):
    market = "sh" if code.startswith("6") or code == "999999" else "sz"
    fpath = rf"{TDX_PATH}\vipdoc\{market}\fzline\{market}{code}.lc5"
    if not os.path.exists(fpath):
        return None
    rows = []
    with open(fpath, "rb") as f:
        while True:
            buf = f.read(32)
            if len(buf) < 32:
                break
            a = struct.unpack("HHfffffII", buf)
            serial_date = a[0]
            minutes = a[1]
            from datetime import datetime, timedelta
            base = datetime(1899, 12, 30)
            dt = base + timedelta(days=int(serial_date))
            date_str = dt.strftime("%Y-%m-%d")
            time_str = f"{minutes // 60:02d}:{minutes % 60:02d}:00"
            rows.append({
                "datetime": f"{date_str} {time_str}",
                "date": date_str,
                "time": time_str,
                "open": a[2],
                "high": a[3],
                "low": a[4],
                "close": a[5],
                "amount": a[6],
                "volume": a[7],
            })
    df = pd.DataFrame(rows)
    return df

def get_stock_name(code):
    for market, prefix in [("shm", "sh"), ("szm", "sz")]:
        fpath = rf"{TDX_PATH}\T0002\hq_cache\{market}.tnf"
        if not os.path.exists(fpath):
            continue
        with open(fpath, "rb") as f:
            f.read(49)
            while True:
                block = f.read(314)
                if len(block) < 314:
                    break
                c = block[0:9].decode("gb2312", errors="ignore").replace("\x00", "").strip()
                if c == code:
                    name = block[24:32].decode("gb2312", errors="ignore").replace("\x00", "").strip()
                    return name
    return ""

def detect_market(code):
    if code.startswith("6") or code == "999999":
        return "SH"
    return "SZ"

def convert_5min_to_30min(df5):
    if df5 is None or len(df5) == 0:
        return None
    m30_slots = [
        ("09:30:00", "10:00:00"),
        ("10:00:00", "10:30:00"),
        ("10:30:00", "11:00:00"),
        ("11:00:00", "11:30:00"),
        ("13:00:00", "13:30:00"),
        ("13:30:00", "14:00:00"),
        ("14:00:00", "14:30:00"),
        ("14:30:00", "15:00:00"),
    ]
    rows = []
    for date_val in sorted(df5["date"].unique()):
        day_df = df5[df5["date"] == date_val]
        for start_t, end_t in m30_slots:
            slot = day_df[(day_df["time"] > start_t) & (day_df["time"] <= end_t)]
            if len(slot) == 0:
                continue
            rows.append({
                "datetime": f"{date_val} {end_t}",
                "date": date_val,
                "open": slot.iloc[0]["open"],
                "high": slot["high"].max(),
                "low": slot["low"].min(),
                "close": slot.iloc[-1]["close"],
                "amount": slot["amount"].sum(),
                "volume": slot["volume"].sum(),
            })
    return pd.DataFrame(rows)
