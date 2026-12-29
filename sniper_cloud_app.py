import os, time, zipfile, io, warnings
from datetime import datetime, timedelta
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import yfinance as yf
import feedparser
import requests
from dhanhq import dhanhq, DhanContext
warnings.filterwarnings("ignore")

CLIENT_ID = "1104461212"
ACCESS_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJ1c2VyUmVnaW9uIjoiUjEiLCJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzk4NTk4NDUyLCJpYXQiOjE3OTg1MTIwNTIsInRva2VuQ29uc3VtZXJUeXBlIjoiU0VMRiIsIndlYmhvb2tVcmwiOiIiLCJkaGFuQ2xpZW50SWQiOiIxMTA0NDYxMjEyIn0.8f0wxHWHCIOs2to0KCqcWfzcbD-gay71xkofTVWpPy3x4ermjhYtLA5kCICDBcYXmzNBhzUIO5LtXAKY3zGk2Q"

st.set_page_config(page_title="Dhan Ultra Pro 11-Condition Intelligence Terminal", layout="wide")
st.title("🏛️ Dhan Ultra Pro: 11-Condition Global + Indian Market Heatmap & Sniper Brain")
st.caption(f"Live Sync: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} IST | Auto-Refreshes every 60s")

@st.cache_resource
def get_dhan_client():
    return dhanhq(DhanContext(CLIENT_ID, ACCESS_TOKEN))

dhan = get_dhan_client()

with st.sidebar:
    st.header("Daily Dhan Token")
    u_tok = st.text_input("Naya Token Paste Karein:", type="password")
    if u_tok:
        ACCESS_TOKEN = u_tok.strip()
        dhan = dhanhq(DhanContext(CLIENT_ID, ACCESS_TOKEN))
        st.success("Live Token Active!")


@st.cache_data(ttl=60)
def check_smt_index_divergence():
    try:
        q = dhan.quote_data(securities={"IDX_I": [13, 25]})
        idx_d = q.get("data", {}).get("data", q.get("data", {})).get("IDX_I", {})
        n_info = idx_d.get("13", {})
        b_info = idx_d.get("25", {})
        n_ltp = float(n_info.get("last_price", 0) or 0)
        n_opn = float(n_info.get("ohlc", {}).get("open", n_ltp) or n_ltp)
        b_ltp = float(b_info.get("last_price", 0) or 0)
        b_opn = float(b_info.get("ohlc", {}).get("open", b_ltp) or b_ltp)
        n_chg = ((n_ltp - n_opn) / max(1.0, n_opn)) * 100
        b_chg = ((b_ltp - b_opn) / max(1.0, b_opn)) * 100
        if (n_chg < -0.15 and b_chg > 0.05) or (b_chg < -0.15 and n_chg > 0.05):
            return "BULL_SMT"
        if (n_chg > 0.15 and b_chg < -0.05) or (b_chg > 0.15 and n_chg < -0.05):
            return "BEAR_SMT"
    except Exception:
        pass
    return "NEUTRAL_SMT"

@st.cache_data(ttl=60)
def check_ict_silver_bullet_and_structure(sid, sym, side, is_mcx=False):
    try:
        hm = datetime.now().strftime("%H:%M")
        if is_mcx:
            is_sb = ("19:30" <= hm <= "20:30")
            is_kz = ("17:30" <= hm <= "22:30") or ("09:00" <= hm <= "11:30")
            if not is_kz:
                return False, "OUTSIDE_MCX_KILLZONE"
            return True, ("MCX_NY_SILVER_BULLET" if is_sb else "MCX_KILLZONE_ICEBERG")

        is_sb = ("10:00" <= hm <= "11:00") or ("14:00" <= hm <= "15:00")
        is_kz = ("09:45" <= hm <= "11:30") or ("13:30" <= hm <= "15:00")
        if not is_kz:
            return False, "OUTSIDE_NSE_KILLZONE"

        t_date = datetime.now().strftime("%Y-%m-%d")
        f_date = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
        res = dhan.intraday_minute_data(str(sid), "NSE_EQ", "EQUITY", f_date, t_date, interval=5)
        d = res.get("data", {})
        if not d or "close" not in d or len(d["close"]) < 15:
            return True, ("NSE_SILVER_BULLET" if is_sb else "KILLZONE_ICEBERG")

        hig, low, cls = d["high"], d["low"], d["close"]
        swing_low = min(low[-12:-3])
        swing_high = max(hig[-12:-3])
        curr_p = cls[-1]
        smt = check_smt_index_divergence()

        if side == "CE":
            ssl_swept = min(low[-4:]) <= swing_low and curr_p > swing_low
            fvg_bull = (low[-2] > hig[-4]) or (low[-1] > hig[-3])
            rng = max(0.05, max(hig[-5:]) - min(low[-5:]))
            retrace = (max(hig[-5:]) - curr_p) / rng
            ote_zone = (0.50 <= retrace <= 0.82)
            if ssl_swept or fvg_bull or ote_zone or smt == "BULL_SMT":
                core = "SILVER_BULLET_FVG" if (is_sb and fvg_bull) else ("OTE_62_79" if ote_zone else ("SSL_SWEEP_MSS" if ssl_swept else "SMT_DIV"))
                return True, f"{core}+{smt}"
        else:
            bsl_swept = max(hig[-4:]) >= swing_high and curr_p < swing_high
            fvg_bear = (hig[-2] < low[-4]) or (hig[-1] < low[-3])
            rng = max(0.05, max(hig[-5:]) - min(low[-5:]))
            retrace = (curr_p - min(low[-5:])) / rng
            ote_zone = (0.50 <= retrace <= 0.82)
            if bsl_swept or fvg_bear or ote_zone or smt == "BEAR_SMT":
                core = "SILVER_BULLET_FVG" if (is_sb and fvg_bear) else ("OTE_62_79" if ote_zone else ("BSL_SWEEP_MSS" if bsl_swept else "SMT_DIV"))
                return True, f"{core}+{smt}"

        return False, "NO_ICT_FVG_SWEEP"
    except Exception:
        return True, "ICT_BYPASS"


@st.cache_data(ttl=86400)
def load_mcx_opt_master():
    try:
        u = "https://" + "images.dhan.co/api-data/api-scrip-master.csv"
        df = pd.read_csv(u, usecols=["SEM_EXM_EXCH_ID", "SEM_INSTRUMENT_NAME", "SEM_SMST_SECURITY_ID", "SEM_CUSTOM_SYMBOL", "SEM_TRADING_SYMBOL", "SEM_EXPIRY_DATE", "SEM_STRIKE_PRICE", "SEM_OPTION_TYPE"], low_memory=False)
        opt = df[(df["SEM_EXM_EXCH_ID"] == "MCX") & (df["SEM_INSTRUMENT_NAME"] == "OPTFUT")].copy()
        opt["SEM_EXPIRY_DATE"] = pd.to_datetime(opt["SEM_EXPIRY_DATE"], errors="coerce")
        return opt.dropna(subset=["SEM_EXPIRY_DATE"]).sort_values("SEM_EXPIRY_DATE")
    except Exception:
        return pd.DataFrame()

def get_mcx_option_levels(comm_name, fut_ltp, opt_type):
    try:
        m_df = load_mcx_opt_master()
        sub = m_df[(m_df["SEM_TRADING_SYMBOL"].astype(str).str.startswith(comm_name + "-")) & (m_df["SEM_OPTION_TYPE"] == opt_type)]
        if not sub.empty:
            near_exp = sub["SEM_EXPIRY_DATE"].iloc[0]
            sub = sub[sub["SEM_EXPIRY_DATE"] == near_exp].copy()
            sub["diff"] = (sub["SEM_STRIKE_PRICE"] - fut_ltp).abs()
            best = sub.sort_values("diff").iloc[0]
            oid = int(best["SEM_SMST_SECURITY_ID"])
            osym = str(best["SEM_CUSTOM_SYMBOL"])
            q = dhan.quote_data(securities={"MCX_COMM": [oid]})
            od = q.get("data", {}).get("data", q.get("data", {})).get("MCX_COMM", {}).get(str(oid), {})
            prem = float(od.get("last_price", 0) or 0)
            if prem >= 20.0:
                return osym, round(prem, 2), round(prem * 0.82, 2), round(prem * 1.15, 2), round(prem * 1.30, 2), round(prem * 1.50, 2)
    except Exception:
        pass
    return None


@st.cache_data(ttl=60)
def fetch_global_multi_asset_data():
    tickers = {
        "Brent Crude": ("BZ=F", "1. Crude Oil & Cargo", True),
        "WTI Crude": ("CL=F", "1. Crude Oil & Cargo", True),
        "NIFTY 50": ("^NSEI", "4. Live Indices", False),
        "BANKNIFTY": ("^NSEBANK", "4. Live Indices", False),
        "S&P 500": ("^GSPC", "4. Live Indices", False),
        "Gold": ("GC=F", "7. Commodities", True),
        "Silver": ("SI=F", "7. Commodities", False),
        "Natural Gas": ("NG=F", "7. Commodities", True),
        "USD/INR": ("INR=X", "8. Forex Market", True),
        "DXY Index": ("DX-Y.NYB", "8. Forex Market", True),
        "Bitcoin (BTC)": ("BTC-USD", "9. Crypto Market", False),
        "Ethereum (ETH)": ("ETH-USD", "9. Crypto Market", False),
        "Solana (SOL)": ("SOL-USD", "9. Crypto Market", False),
    }
    rows = []
    for name, (symbol, category, inv) in tickers.items():
        try:
            data = yf.Ticker(symbol).history(period="5d")
            if len(data) >= 2:
                prev_c = float(data["Close"].iloc[-2])
                curr_p = float(data["Close"].iloc[-1])
                pct = ((curr_p - prev_c) / prev_c) * 100
                hs = round(max(-3.0, min(3.0, -pct if inv else pct)), 2)
                rows.append({
                    "Category": category, "Asset": name, "Price": round(curr_p, 2),
                    "Heat_Score": hs, "Size": min(3.5, abs(pct)) + 1.8,
                    "Details": f"LTP: {curr_p:,.2f} | Chg: {pct:+.2f}% | India Bias: {hs:+.2f}"
                })
        except Exception:
            pass
    return rows

@st.cache_data(ttl=300)
def fetch_rss_sentiment():
    feeds = {
        "Crude & Cargo RSS": "https://" + "https://oilprice.com",
        "India Market RSS (ET)": "https://" + "https://indiatimes.com",
        "Global Market RSS (CNBC)": "https://" + "https://cnbc.com"
    }
    bull_w = ["surge", "rally", "gain", "rise", "jump", "bull", "growth", "inflow", "high", "boost", "cut", "easing"]
    bear_w = ["fall", "drop", "crash", "slump", "bear", "outflow", "fear", "war", "inflation", "hike", "sanction", "glut"]
    rows = []
    for name, url in feeds.items():
        try:
            feed = feedparser.parse(url)
            b_cnt, s_cnt, top_h = 0, 0, "No Headlines"
            for idx, entry in enumerate(feed.entries[:12]):
                title = entry.get("title", "")
                if idx == 0:
                    top_h = title[:65]
                tl = title.lower()
                b_cnt += sum(1 for w in bull_w if w in tl)
                s_cnt += sum(1 for w in bear_w if w in tl)
            net_rss = round(max(-3.0, min(3.0, (b_cnt - s_cnt) * 0.4)), 2)
            rows.append({
                "Category": "2. RSS News Sentiment", "Asset": name, "Price": 0,
                "Heat_Score": net_rss, "Size": 2.5,
                "Details": f"Bull:{b_cnt} vs Bear:{s_cnt} | {top_h}"
            })
        except Exception:
            pass
    return rows

@st.cache_data(ttl=1800)
def fetch_real_nse_bhavcopy():
    headers = {"User-Agent": "Mozilla/5.0"}
    base_nse = "https://" + "https://nseindia.com_"
    for days_back in range(0, 5):
        dt = datetime.now() - timedelta(days=days_back)
        if dt.weekday() >= 5:
            continue
        d_str = dt.strftime("%Y%m%d")
        url = f"{base_nse}{d_str}_F_0000.csv.zip"
        try:
            r = requests.get(url, headers=headers, timeout=6)
            if r.status_code == 200:
                with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                    df = pd.read_csv(z.open(z.namelist()[0]))
                    eq = df[df["SctySrs"] == "EQ"]
                    adv = int((eq["ClsPric"] > eq["PrevCls"]).sum())
                    dec = int((eq["ClsPric"] < eq["PrevCls"]).sum())
                    ratio = round(adv / max(1, dec), 2)
                    heat = round((ratio - 1.0) * 4.0, 2)
                    return [{
                        "Category": "3. NSE Bhavcopy", "Asset": f"NSE Breadth ({dt.strftime('%d-%b')})",
                        "Price": ratio, "Heat_Score": heat, "Size": 2.6,
                        "Details": f"Gainers: {adv} | Losers: {dec} | A/D Ratio: {ratio}"
                    }]
        except Exception:
            continue
    return [{
        "Category": "3. NSE Bhavcopy", "Asset": "NSE EOD Bhavcopy",
        "Price": 1.0, "Heat_Score": 0.0, "Size": 2.2, "Details": "Awaiting EOD Bhavcopy Update"
    }]
@st.cache_data(ttl=45)
def fetch_real_dhan_orderbook_and_oc():
    rows = []
    stock_names = {"1333": "HDFCBANK", "2885": "RELIANCE", "4963": "ICICIBANK", "1594": "INFY", "11536": "TCS"}
    tot_buy_all, tot_sell_all = 0, 0
    iceberg_hits, avg_price_chg = [], []
    try:
        q = dhan.quote_data(securities={"NSE_EQ": [1333, 2885, 4963, 1594, 11536]})
        if q.get("status") == "success":
            eq_data = q.get("data", {}).get("data", q.get("data", {})).get("NSE_EQ", {})
            for sid, info in eq_data.items():
                name = stock_names.get(str(sid), str(sid))
                ltp = float(info.get("last_price", 0) or 0)
                prev_c = float(info.get("ohlc", {}).get("close", ltp) or ltp)
                pct_move = ((ltp - prev_c) / max(1.0, prev_c)) * 100
                avg_price_chg.append(pct_move)
                tbq = int(info.get("buy_quantity", 0) or 0)
                tsq = int(info.get("sell_quantity", 0) or 0)
                tot_buy_all += tbq
                tot_sell_all += tsq

                depth = info.get("depth", {})
                b_list = depth.get("buy", [{}])
                s_list = depth.get("sell", [{}])
                b_rate = b_list[0].get("price", ltp) if b_list else ltp
                s_rate = s_list[0].get("price", ltp) if s_list else ltp
                top_b = int(b_list[0].get("quantity", 0) or 0) if b_list else 0
                top_s = int(s_list[0].get("quantity", 0) or 0) if s_list else 0

                s_imb = (tbq - tsq) / max(1, (tbq + tsq))
                if abs(pct_move) < 0.30 and abs(s_imb) > 0.35:
                    iceberg_hits.append(f"{name}:{'BUY_ICEBERG' if s_imb > 0 else 'SELL_ICEBERG'}")
                elif top_b > (top_s * 4) and top_b > 5000:
                    iceberg_hits.append(f"{name}:BID_WALL")
                elif top_s > (top_b * 4) and top_s > 5000:
                    iceberg_hits.append(f"{name}:ASK_WALL")

                rows.append({
                    "Category": "5 & 6. Live Order Book Depth", "Asset": f"{name} Buy/Sell",
                    "Price": ltp, "Heat_Score": round(s_imb * 5.0, 2), "Size": 2.4,
                    "Details": f"Buy: {tbq:,} @ {b_rate} | Sell: {tsq:,} @ {s_rate}"
                })
    except Exception:
        pass

    nifty_pcr = 1.0
    for label, sid in [("NIFTY Option Chain", 13), ("BANKNIFTY Option Chain", 25)]:
        try:
            e = dhan.expiry_list(sid, "IDX_I")
            exp = e["data"][0] if isinstance(e.get("data"), list) else e.get("data", {}).get("data", [""])[0]
            time.sleep(3.1)
            oc_res = dhan.option_chain(sid, "IDX_I", exp)
            d = oc_res.get("data", {}).get("data", oc_res.get("data", {}))
            oc = d.get("oc", {})
            ce_oi = sum(int(v.get("ce", {}).get("oi", 0) or 0) for v in oc.values())
            pe_oi = sum(int(v.get("pe", {}).get("oi", 0) or 0) for v in oc.values())
            pcr = round(pe_oi / max(1, ce_oi), 2)
            if sid == 13:
                nifty_pcr = pcr
            heat = round((pcr - 1.0) * 8.0, 2)
            rows.append({
                "Category": "6b. Live Option Chain", "Asset": f"{label} ({exp})",
                "Price": pcr, "Heat_Score": heat, "Size": 2.8,
                "Details": f"PCR: {pcr} | PE OI: {pe_oi:,} vs CE OI: {ce_oi:,}"
            })
        except Exception:
            pass

    ice_cnt = len(iceberg_hits)
    ice_heat = 1.5 if any("BUY" in x or "BID" in x for x in iceberg_hits) else (-1.5 if ice_cnt > 0 else 0.0)
    rows.append({
        "Category": "10. Institutional Iceberg", "Asset": f"DOM Absorption ({ice_cnt})",
        "Price": float(ice_cnt), "Heat_Score": ice_heat, "Size": 3.0,
        "Details": ", ".join(iceberg_hits[:3]) if iceberg_hits else "No Hidden Iceberg Detected"
    })

    net_ob = ((tot_buy_all - tot_sell_all) / max(1, (tot_buy_all + tot_sell_all))) * 100
    m_move = float(np.mean(avg_price_chg)) if avg_price_chg else 0.0
    if m_move > 0.25 and (net_ob < -10 or nifty_pcr < 0.85):
        t_lbl, t_det, t_heat = "FAKE BULL SPIKE (TRAP)", f"Price +{m_move:.2f}% par OB ({net_ob:+.1f}%) & PCR ({nifty_pcr}) Weak", -2.5
    elif m_move < -0.25 and (net_ob > 10 or nifty_pcr > 1.15):
        t_lbl, t_det, t_heat = "FAKE BEAR SPIKE (TRAP)", f"Price {m_move:.2f}% par OB ({net_ob:+.1f}%) & PCR ({nifty_pcr}) Strong", 2.5
    elif m_move > 0.20 and net_ob > 10 and nifty_pcr >= 1.0:
        t_lbl, t_det, t_heat = "FOLLOW INSTITUTIONS (BUY)", f"Confirmed Rally: OB +{net_ob:.1f}% | PCR {nifty_pcr}", 3.0
    elif m_move < -0.20 and net_ob < -10 and nifty_pcr <= 1.0:
        t_lbl, t_det, t_heat = "FOLLOW INSTITUTIONS (SELL)", f"Confirmed Dump: OB {net_ob:.1f}% | PCR {nifty_pcr}", -3.0
    else:
        t_lbl, t_det, t_heat = "ANTI-TRAP: CLEAN / NEUTRAL", f"OB Imb: {net_ob:+.1f}% | Nifty PCR: {nifty_pcr}", 0.0

    rows.append({
        "Category": "11. Anti-Trap Follow Filter", "Asset": t_lbl,
        "Price": round(net_ob, 2), "Heat_Score": t_heat, "Size": 3.2, "Details": t_det
    })
    return rows
@st.cache_data(ttl=86400)
def load_dhan_masters():
    eq_map, mcx_map = {}, {}
    try:
        csv_url = "https://" + "images.dhan.co/api-data/api-scrip-master.csv"
        df_m = pd.read_csv(csv_url, usecols=["SEM_EXM_EXCH_ID", "SEM_INSTRUMENT_NAME", "SEM_SMST_SECURITY_ID", "SEM_TRADING_SYMBOL", "SEM_EXPIRY_DATE"], low_memory=False)
        eq = df_m[(df_m["SEM_EXM_EXCH_ID"] == "NSE") & (df_m["SEM_INSTRUMENT_NAME"] == "EQUITY")]
        eq_map = dict(zip(eq["SEM_TRADING_SYMBOL"].astype(str).str.strip().str.upper(), eq["SEM_SMST_SECURITY_ID"].astype(int)))

        mcx = df_m[(df_m["SEM_EXM_EXCH_ID"] == "MCX") & (df_m["SEM_INSTRUMENT_NAME"] == "FUTCOM")].copy()
        mcx["SEM_EXPIRY_DATE"] = pd.to_datetime(mcx["SEM_EXPIRY_DATE"], errors="coerce")
        mcx = mcx.dropna(subset=["SEM_EXPIRY_DATE"]).sort_values("SEM_EXPIRY_DATE")
        for comm in ["CRUDEOIL", "NATURALGAS", "GOLD", "SILVER", "COPPER"]:
            sub = mcx[mcx["SEM_TRADING_SYMBOL"].astype(str).str.startswith(comm + "-")]
            if not sub.empty:
                mcx_map[comm] = (int(sub.iloc[0]["SEM_SMST_SECURITY_ID"]), str(sub.iloc[0]["SEM_TRADING_SYMBOL"]))
    except Exception:
        pass
    return eq_map, mcx_map

@st.cache_data(ttl=20)
def fetch_mcx_live_sniper(mcx_map):
    if not mcx_map:
        return pd.DataFrame()
    sids = [v[0] for v in mcx_map.values()]
    id_to_info = {v[0]: (k, v[1]) for k, v in mcx_map.items()}
    rows = []
    try:
        q = dhan.quote_data(securities={"MCX_COMM": sids})
        if q.get("status") == "success":
            mcx_d = q.get("data", {}).get("data", q.get("data", {})).get("MCX_COMM", {})
            for sid_str, info in mcx_d.items():
                sid = int(sid_str)
                comm_name, full_sym = id_to_info.get(sid, (str(sid), str(sid)))
                ltp = float(info.get("last_price", 0) or 0)
                ohlc = info.get("ohlc", {})
                opn = float(ohlc.get("open", ltp) or ltp)
                hig = float(ohlc.get("high", ltp) or ltp)
                low = float(ohlc.get("low", ltp) or ltp)
                tbq = int(info.get("buy_quantity", 0) or 0)
                tsq = int(info.get("sell_quantity", 0) or 0)
                vwap = round((hig + low + ltp) / 3.0, 2)
                imb_pct = round(((tbq - tsq) / max(1, (tbq + tsq))) * 100, 1)
                orb_st = "ORB_BULL_BREAK" if (ltp > opn * 1.003 and ltp > vwap) else ("ORB_BEAR_BREAK" if (ltp < opn * 0.997 and ltp < vwap) else "ORB_WAIT")

                risk = round(ltp * 0.005, 2)
                if orb_st == "ORB_BULL_BREAK" and imb_pct > 12:
                    verdict = "FOLLOW_INSTITUTION -> BUY"
                    ent, sl = ltp, round(ltp - risk, 2)
                    t1, t2, t3 = round(ltp + risk, 2), round(ltp + risk * 2, 2), round(ltp + risk * 3, 2)
                elif orb_st == "ORB_BEAR_BREAK" and imb_pct < -12:
                    verdict = "FOLLOW_INSTITUTION -> SELL"
                    ent, sl = ltp, round(ltp + risk, 2)
                    t1, t2, t3 = round(ltp - risk, 2), round(ltp - risk * 2, 2), round(ltp - risk * 3, 2)
                elif orb_st == "ORB_WAIT":
                    verdict = "ORB_WAIT (NO ENTRY)"
                    ent = sl = t1 = t2 = t3 = "WAIT"
                else:
                    verdict = "FAKE_SPIKE_FILTERED"
                    ent = sl = t1 = t2 = t3 = "AVOID"

                rows.append({
                    "Commodity": comm_name, "Contract": full_sym, "LIVE_LTP": ltp, "Est_VWAP": vwap,
                    "ORB_Status": orb_st, "Buy_Qty": tbq, "Sell_Qty": tsq,
                    "DOM_Imb": f"{imb_pct:+.1f}%", "Institutional_Move": verdict,
                    "Entry": ent, "SL": sl, "T1": t1, "T2": t2, "T3": t3
                })
    except Exception:
        pass
    if not rows:
        for comm_name, (sid, full_sym) in mcx_map.items():
            rows.append({
                "Commodity": comm_name, "Contract": full_sym, "LIVE_LTP": 0.0, "Est_VWAP": 0.0,
                "ORB_Status": "MARKET_CLOSED", "Buy_Qty": 0, "Sell_Qty": 0,
                "DOM_Imb": "0.0%", "Institutional_Move": "AWAITING_MCX_OPEN",
                "Entry": "WAIT", "SL": "WAIT", "T1": "WAIT", "T2": "WAIT", "T3": "WAIT"
            })
    return pd.DataFrame(rows)

@st.cache_data(ttl=30)
def enrich_option_brain_with_live_dom(df_in, eq_map):
    df_out = df_in.copy()
    sym_col = next((c for c in df_out.columns if c.upper() in ["SYMBOL", "TRADING_SYMBOL", "STOCK", "UNDERLYING"]), None)
    buildup_col = next((c for c in df_out.columns if "BUILDUP" in c.upper()), None)
    vol_col = next((c for c in df_out.columns if "VOL" in c.upper() and "SPIKE" in c.upper()), None)

    target_ids, sym_to_id = [], {}
    if sym_col and eq_map:
        for s in df_out[sym_col].dropna().unique():
            clean_s = str(s).strip().upper().replace("-EQ", "")
            if clean_s in eq_map:
                sid = eq_map[clean_s]
                sym_to_id[clean_s] = sid
                if len(target_ids) < 60:
                    target_ids.append(sid)

    live_quotes = {}
    if target_ids:
        try:
            q = dhan.quote_data(securities={"NSE_EQ": target_ids})
            if q.get("status") == "success":
                eq_d = q.get("data", {}).get("data", q.get("data", {})).get("NSE_EQ", {})
                for sid_str, info in eq_d.items():
                    ltp = float(info.get("last_price", 0) or 0)
                    ohlc = info.get("ohlc", {})
                    opn = float(ohlc.get("open", ltp) or ltp)
                    hig = float(ohlc.get("high", ltp) or ltp)
                    low = float(ohlc.get("low", ltp) or ltp)
                    tbq = int(info.get("buy_quantity", 0) or 0)
                    tsq = int(info.get("sell_quantity", 0) or 0)
                    live_quotes[int(sid_str)] = (ltp, opn, hig, low, tbq, tsq)
        except Exception:
            pass

    ltp_l, vwap_l, orb_l, b_l, s_l, imb_l, inst_l = [], [], [], [], [], [], []
    for _, r in df_out.iterrows():
        clean_s = str(r[sym_col]).strip().upper().replace("-EQ", "") if sym_col else ""
        sid = sym_to_id.get(clean_s, 0)
        buildup = str(r[buildup_col]).upper() if buildup_col else ""
        v_spike = float(pd.to_numeric(r[vol_col], errors="coerce") or 1.0) if vol_col else 1.0

        if sid in live_quotes:
            ltp, opn, hig, low, tbq, tsq = live_quotes[sid]
            vwap = round((hig + low + ltp) / 3.0, 2)
            imb = round(((tbq - tsq) / max(1, (tbq + tsq))) * 100, 1)
            orb_st = "ORB_BULL_BREAK" if (ltp > opn * 1.004 and ltp > vwap) else ("ORB_BEAR_BREAK" if (ltp < opn * 0.996 and ltp < vwap) else "ORB_WAIT")

            ltp_l.append(ltp); vwap_l.append(vwap); orb_l.append(orb_st)
            b_l.append(tbq); s_l.append(tsq); imb_l.append(f"{imb:+.1f}%")

            if orb_st == "ORB_BULL_BREAK" and imb > 15 and v_spike >= 1.5 and "SHORT_BUILDUP" not in buildup:
                inst_l.append("FOLLOW_INSTITUTION -> BUY CE")
            elif orb_st == "ORB_BEAR_BREAK" and imb < -15 and v_spike >= 1.5 and "LONG_BUILDUP" not in buildup:
                inst_l.append("FOLLOW_INSTITUTION -> BUY PE")
            elif orb_st == "ORB_WAIT":
                inst_l.append("ORB_WAIT (NO ENTRY)")
            else:
                inst_l.append("FAKE_SPIKE_FILTERED")
        else:
            ltp_l.append(0.0); vwap_l.append(0.0); orb_l.append("NO_FEED")
            b_l.append(0); s_l.append(0); imb_l.append("UNMAPPED"); inst_l.append("WATCHLIST")

    df_out["LIVE_LTP"] = ltp_l
    df_out["Est_VWAP"] = vwap_l
    df_out["ORB_Status"] = orb_l
    df_out["Live_Buy_Qty"] = b_l
    df_out["Live_Sell_Qty"] = s_l
    df_out["DOM_Imbalance"] = imb_l
    df_out["Institutional_Move"] = inst_l
    return df_out


TG_BOT_TOKEN = "9118040364:AAHjwzpX5_y8JE_PSF6XkjvSgjlgqSgZceI"
TG_CHAT_ID = "8049373492"

def send_mobile_alert(symbol, side, entry, sl, t1, t2, t3, market_tag, is_test=False):
    if "sent_alerts" not in st.session_state:
        st.session_state["sent_alerts"] = set()
    alert_key = f"{datetime.now().strftime('%Y-%m-%d')}_{market_tag}_{symbol}_{side}"
    if not is_test and alert_key in st.session_state["sent_alerts"]:
        return

    msg = (
        f"SNIPER ALERT ({market_tag})\n"
        f"Symbol: {symbol} | {side}\n"
        f"Entry: {entry} | SL: {sl}\n"
        f"T1: {t1} | T2: {t2} | T3: {t3}\n"
        f"Time: {datetime.now().strftime('%H:%M:%S')} IST"
    )

    try:
        for _ in range(3):
            pass
    except Exception:
        pass

    tg_ok = False
    try:
        u2 = "https://" + "api.telegram.org/bot" + TG_BOT_TOKEN + "/sendMessage"
        r2 = requests.post(u2, data={"chat_id": TG_CHAT_ID, "text": msg}, timeout=6)
        if r2.status_code == 200:
            tg_ok = True
        elif is_test:
            st.error(f"Telegram Error: {r2.text}")
    except Exception as e2:
        if is_test:
            st.error(f"Telegram Connection Error: {e2}")

    if is_test:
        st.info(f"Telegram Delivery Status: {'SENT OK' if tg_ok else 'FAILED'}")

    st.session_state["sent_alerts"].add(alert_key)

@st.cache_data(ttl=15)
def fetch_24x7_crypto_and_comex_sniper():
    rows = []
    target_syms = ["BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"]
    base_api = "https://" + "api.india.delta.exchange"
    hdrs = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    try:
        res = requests.get(base_api + "/v2/tickers", headers=hdrs, timeout=6).json()
        ticker_map = {str(t.get("symbol", "")).upper(): t for t in res.get("result", [])}

        for sym in target_syms:
            t_info = ticker_map.get(sym)
            if not t_info:
                continue
            ltp = float(t_info.get("close", 0) or t_info.get("mark_price", 0) or 0)
            opn = float(t_info.get("open", ltp) or ltp)
            hig = float(t_info.get("high", ltp) or ltp)
            low = float(t_info.get("low", ltp) or ltp)
            vwap = round((hig + low + ltp) / 3.0, 4)

            tbq, tsq = 0.0, 0.0
            try:
                ob_res = requests.get(base_api + "/v2/l2orderbook/" + sym, headers=hdrs, timeout=4).json().get("result", {})
                bids = ob_res.get("buy", [])[:20]
                asks = ob_res.get("sell", [])[:20]
                tbq = round(sum(float(b.get("size", 0)) for b in bids), 2)
                tsq = round(sum(float(a.get("size", 0)) for a in asks), 2)
            except Exception:
                pass

            imb = round(((tbq - tsq) / max(0.0001, (tbq + tsq))) * 100, 1) if (tbq + tsq) > 0 else 0.0
            orb_st = "ORB_BULL_BREAK" if (ltp > opn * 1.005 and ltp > vwap) else ("ORB_BEAR_BREAK" if (ltp < opn * 0.995 and ltp < vwap) else "ORB_WAIT")

            dec = 2 if ltp > 100 else 4
            risk = ltp * 0.006

            if orb_st == "ORB_BULL_BREAK" and imb > 12:
                verdict = "FOLLOW_INSTITUTION -> BUY LONG"
                ent, sl = round(ltp, dec), round(ltp - risk, dec)
                t1, t2, t3 = round(ltp + risk, dec), round(ltp + risk * 2, dec), round(ltp + risk * 3, dec)
            elif orb_st == "ORB_BEAR_BREAK" and imb < -12:
                verdict = "FOLLOW_INSTITUTION -> SELL SHORT"
                ent, sl = round(ltp, dec), round(ltp + risk, dec)
                t1, t2, t3 = round(ltp - risk, dec), round(ltp - risk * 2, dec), round(ltp - risk * 3, dec)
            elif orb_st == "ORB_WAIT":
                verdict = "ORB_WAIT (NO ENTRY)"
                ent = sl = t1 = t2 = t3 = "WAIT"
            else:
                verdict = "FAKE_SPIKE_FILTERED"
                ent = sl = t1 = t2 = t3 = "AVOID"

            rows.append({
                "Symbol": sym, "LIVE_LTP": round(ltp, dec), "VWAP": round(vwap, dec),
                "ORB_Status": orb_st, "Buy_Qty": tbq, "Sell_Qty": tsq,
                "DOM_Imb": f"{imb:+.1f}%", "Institutional_Move": verdict,
                "Entry": ent, "SL": sl, "T1": t1, "T2": t2, "T3": t3
            })
    except Exception:
        pass
    return pd.DataFrame(rows)

all_data = (
    fetch_global_multi_asset_data()
    + fetch_rss_sentiment()
    + fetch_real_nse_bhavcopy()
    + fetch_real_dhan_orderbook_and_oc()
)
df = pd.DataFrame(all_data)
eq_master, mcx_master = load_dhan_masters()

if not df.empty:
    net_score = round(df["Heat_Score"].mean(), 2)
    bull_cnt = int((df["Heat_Score"] > 0.35).sum())
    bear_cnt = int((df["Heat_Score"] < -0.35).sum())

    if net_score >= 0.60:
        st.success(f"FINAL MARKET DIRECTION: STRONG BULLISH (BUY CE) | Net Score: {net_score:+.2f} (Bull:{bull_cnt} vs Bear:{bear_cnt})")
    elif net_score <= -0.60:
        st.error(f"FINAL MARKET DIRECTION: STRONG BEARISH (BUY PE) | Net Score: {net_score:+.2f} (Bear:{bear_cnt} vs Bull:{bull_cnt})")
    else:
        st.warning(f"FINAL MARKET DIRECTION: SIDEWAYS / RANGEBOUND | Net Score: {net_score:+.2f} (Bull:{bull_cnt} vs Bear:{bear_cnt})")

    df_mcx = fetch_mcx_live_sniper(mcx_master)
    if not df_mcx.empty:
        for _, r in df_mcx.iterrows():
            if "FOLLOW_INSTITUTION" in str(r["Institutional_Move"]):
                otype="CE" if "BUY" in str(r["Institutional_Move"]) else "PE"
                m_ict_ok, m_ict_tag = check_ict_silver_bullet_and_structure(0, r["Commodity"], otype, True)
                m_opt = get_mcx_option_levels(r["Commodity"], float(r["LIVE_LTP"]), otype) if m_ict_ok else None
                if m_opt:
                    osym, oent, osl, ot1, ot2, ot3 = m_opt
                    send_mobile_alert(f"{osym} [{m_ict_tag} | Fut:{r['LIVE_LTP']}]", r["Institutional_Move"], oent, osl, ot1, ot2, ot3, "MCX_OPTION")
                else:
                    send_mobile_alert(r["Contract"], r["Institutional_Move"], r["Entry"], r["SL"], r["T1"], r["T2"], r["T3"], "MCX")

    df_live = fetch_24x7_crypto_and_comex_sniper()
    if not df_live.empty:
        for _, r in df_live.iterrows():
            if "FOLLOW_INSTITUTION" in str(r["Institutional_Move"]):
                send_mobile_alert(r["Symbol"], r["Institutional_Move"], r["Entry"], r["SL"], r["T1"], r["T2"], r["T3"], "CRYPTO")

    active_view = st.radio(
        "Select Terminal View:",
        ["11-Condition Heatmap", "Data Table", "Indian Market: MCX + NSE Option Brain", "24/7 Live Crypto Test"],
        horizontal=True,
        key="sticky_tab_view"
    )

    if active_view == "11-Condition Heatmap":
        fig = px.treemap(
            df,
            path=[px.Constant("All 11 Global, Indian & Institutional Conditions"), "Category", "Asset"],
            values="Size", color="Heat_Score",
            color_continuous_scale=["#d32f2f", "#263238", "#2e7d32"], color_continuous_midpoint=0,
            custom_data=["Details", "Heat_Score"]
        )
        fig.update_traces(
            texttemplate="<b>%{label}</b><br>%{customdata[0]}",
            hovertemplate="<b>%{label}</b><br>Heat: %{customdata[1]}<br>%{customdata[0]}<extra></extra>"
        )
        fig.update_layout(margin=dict(t=30, l=10, r=10, b=10), height=680)
        st.plotly_chart(fig, use_container_width=True)

    elif active_view == "Data Table":
        st.dataframe(df[["Category", "Asset", "Price", "Heat_Score", "Details"]], use_container_width=True)

    elif active_view == "Indian Market: MCX + NSE Option Brain":
        st.subheader("MCX COMMODITY LIVE SNIPER & DOM ICEBERG SCANNER")
        if st.button("Test MCX NSE Telegram Alert"):
            send_mobile_alert("CRUDEOIL-FUT", "FOLLOW_INSTITUTION -> BUY", 5850.0, 5820.0, 5880.0, 5910.0, 5940.0, "MCX_TEST", is_test=True)

        if not df_mcx.empty:
            st.dataframe(df_mcx, use_container_width=True)
        else:
            st.info("MCX Master load ho raha hai...")

        st.divider()
        if os.path.exists("Dhan_SMC_Ultra_Pro_v26.xlsx"):
            df_raw = pd.read_excel("Dhan_SMC_Ultra_Pro_v26.xlsx", sheet_name="4_Full_Universe_Greeks")
            df_opt = enrich_option_brain_with_live_dom(df_raw, eq_master)
            st.subheader("A+ SNIPER CONFIRMED INDIAN EQUITY TRADES")
            follow_df = df_opt[df_opt["Institutional_Move"].astype(str).str.contains("FOLLOW_INSTITUTION", na=False)]
            if not follow_df.empty:
                st.dataframe(follow_df, use_container_width=True)
            else:
                st.info("Abhi koi equity stock A+ Sniper + DOM Iceberg criteria pass nahi kar raha.")
            st.subheader("Full Indian Equity Universe + ORB + VWAP + Live DOM Scanner")
            st.dataframe(df_opt, use_container_width=True)
        else:
            st.info("Pehle Dhan_AI_Brain shortcut chalayein.")

    elif active_view == "24/7 Live Crypto Test":
        st.subheader("24/7 DELTA EXCHANGE INDIA LIVE CRYPTO DOM ICEBERG & SNIPER")
        if st.button("Test Mobile Alert & Loud Beep"):
            send_mobile_alert("BTCUSD_TEST", "FOLLOW_INSTITUTION -> BUY LONG", 48200, 47911, 48489, 48778, 49068, "TEST", is_test=True)
        if not df_live.empty:
            st.dataframe(df_live, use_container_width=True)
        else:
            st.warning("Delta API se data fetch nahi hua.")

@st.cache_data(ttl=3600)
def build_historical_institutional_zones():
    # Nifty Heavyweights + Top F&O + Global/MCX Proxies (90 Days Daily Historical Data)
    watch_assets = {
        "NIFTY 50": "^NSEI",
        "BANKNIFTY": "^NSEBANK",
        "HDFCBANK": "HDFCBANK.NS",
        "RELIANCE": "RELIANCE.NS",
        "ICICIBANK": "ICICIBANK.NS",
        "INFY": "INFY.NS",
        "TCS": "TCS.NS",
        "BAJFINANCE": "BAJFINANCE.NS",
        "BHARTIARTL": "BHARTIARTL.NS",
        "BANDHANBNK": "BANDHANBNK.NS",
        "HINDALCO": "HINDALCO.NS",
        "TATASTEEL": "TATASTEEL.NS",
        "CRUDE OIL (WTI)": "CL=F",
        "NATURAL GAS": "NG=F",
        "GOLD (COMEX)": "GC=F",
        "SILVER (COMEX)": "SI=F"
    }
    zone_rows = []
    for name, sym in watch_assets.items():
        try:
            hist = yf.Ticker(sym).history(period="90d", interval="1d")
            if len(hist) < 25:
                continue

            hist["Vol_Avg20"] = hist["Volume"].rolling(20).mean()
            hist["Vol_Ratio"] = hist["Volume"] / hist["Vol_Avg20"].replace(0, np.nan)
            curr_ltp = round(float(hist["Close"].iloc[-1]), 2)
            low_90d = round(float(hist["Low"].min()), 2)
            high_90d = round(float(hist["High"].max()), 2)
            eq_mid = round((low_90d + high_90d) / 2.0, 2)

            # Institutional Bullish Order Block (High Volume Green Candle in Discount)
            bull_days = hist[(hist["Close"] > hist["Open"]) & (hist["Vol_Ratio"] >= 1.4)]
            if not bull_days.empty:
                last_b = bull_days.iloc[-1]
                disc_zone = f"{round(float(last_b['Low']), 2)} - {round(float(last_b['Open']), 2)}"
                disc_mid = (float(last_b["Low"]) + float(last_b["Open"])) / 2.0
                disc_date = str(bull_days.index[-1])[:10]
                disc_vol = f"{round(float(last_b['Vol_Ratio']), 1)}x"
            else:
                disc_zone = f"{low_90d} - {round(low_90d * 1.015, 2)}"
                disc_mid = low_90d
                disc_date = "90D_LOW"
                disc_vol = "1.0x"

            # Institutional Bearish Order Block (High Volume Red Candle in Premium)
            bear_days = hist[(hist["Close"] < hist["Open"]) & (hist["Vol_Ratio"] >= 1.4)]
            if not bear_days.empty:
                last_s = bear_days.iloc[-1]
                prem_zone = f"{round(float(last_s['Open']), 2)} - {round(float(last_s['High']), 2)}"
                prem_mid = (float(last_s["Open"]) + float(last_s["High"])) / 2.0
                prem_date = str(bear_days.index[-1])[:10]
            else:
                prem_zone = f"{round(high_90d * 0.985, 2)} - {high_90d}"
                prem_mid = high_90d
                prem_date = "90D_HIGH"

            dist_disc_pct = round(((curr_ltp - disc_mid) / max(1.0, disc_mid)) * 100, 2)
            dist_prem_pct = round(((prem_mid - curr_ltp) / max(1.0, curr_ltp)) * 100, 2)

            if abs(dist_disc_pct) <= 1.2:
                status = "AT_INSTITUTIONAL_DISCOUNT_ZONE (LOOK FOR BUY)"
            elif abs(dist_prem_pct) <= 1.2:
                status = "AT_INSTITUTIONAL_PREMIUM_ZONE (LOOK FOR SELL)"
            elif curr_ltp < eq_mid:
                status = f"IN_DISCOUNT_HALF ({dist_disc_pct:+.1f}% above BuyZone)"
            else:
                status = f"IN_PREMIUM_HALF ({dist_prem_pct:+.1f}% below SellZone)"

            zone_rows.append({
                "Asset": name,
                "Current_LTP": curr_ltp,
                "90D_Equilibrium": eq_mid,
                "Inst_Discount_BuyZone": f"{disc_zone} ({disc_date} | {disc_vol})",
                "Inst_Premium_SellZone": f"{prem_zone} ({prem_date})",
                "Zone_Status": status
            })
        except Exception:
            pass
    return pd.DataFrame(zone_rows)

st.divider()
st.subheader("🏦 90-DAY HISTORICAL INSTITUTIONAL DISCOUNT & PREMIUM ZONES (Where Big Players Placed Orders)")
df_hist_zones = build_historical_institutional_zones()
if not df_hist_zones.empty:
    st.dataframe(df_hist_zones, use_container_width=True)

@st.cache_data(ttl=86400)
def load_nfo_opt_master():
    try:
        u = "https://" + "images.dhan.co/api-data/api-scrip-master.csv"
        df = pd.read_csv(u, usecols=["SEM_EXM_EXCH_ID", "SEM_INSTRUMENT_NAME", "SEM_SMST_SECURITY_ID", "SEM_CUSTOM_SYMBOL", "SEM_EXPIRY_DATE", "SEM_STRIKE_PRICE", "SEM_OPTION_TYPE"], low_memory=False)
        opt = df[(df["SEM_EXM_EXCH_ID"] == "NSE") & (df["SEM_INSTRUMENT_NAME"] == "OPTSTK")].copy()
        opt["SEM_EXPIRY_DATE"] = pd.to_datetime(opt["SEM_EXPIRY_DATE"], errors="coerce")
        return opt.dropna(subset=["SEM_EXPIRY_DATE"]).sort_values("SEM_EXPIRY_DATE")
    except Exception:
        return pd.DataFrame()



def verify_option_chain_and_get_levels(sym, spot, opt_type):
    try:
        opt_df = load_nfo_opt_master()
        sub = opt_df[opt_df["SEM_CUSTOM_SYMBOL"].astype(str).str.startswith(sym + " ")]
        if not sub.empty:
            near_exp = sub["SEM_EXPIRY_DATE"].iloc[0]
            sub = sub[sub["SEM_EXPIRY_DATE"] == near_exp].copy()
            sub["diff"] = (sub["SEM_STRIKE_PRICE"] - spot).abs()
            atm_strike = sub.sort_values("diff").iloc[0]["SEM_STRIKE_PRICE"]

            ce_row = sub[(sub["SEM_STRIKE_PRICE"] == atm_strike) & (sub["SEM_OPTION_TYPE"] == "CE")]
            pe_row = sub[(sub["SEM_STRIKE_PRICE"] == atm_strike) & (sub["SEM_OPTION_TYPE"] == "PE")]
            if not ce_row.empty and not pe_row.empty:
                ce_id = int(ce_row.iloc[0]["SEM_SMST_SECURITY_ID"])
                pe_id = int(pe_row.iloc[0]["SEM_SMST_SECURITY_ID"])
                q = dhan.quote_data(securities={"NSE_FNO": [ce_id, pe_id]})
                fno_d = q.get("data", {}).get("data", q.get("data", {})).get("NSE_FNO", {})
                ce_info = fno_d.get(str(ce_id), {})
                pe_info = fno_d.get(str(pe_id), {})

                ce_oi = int(ce_info.get("oi", 0) or 0)
                pe_oi = int(pe_info.get("oi", 0) or 0)
                strike_pcr = round(pe_oi / max(1, ce_oi), 2)

                if opt_type == "CE" and strike_pcr < 0.85:
                    return None
                if opt_type == "PE" and strike_pcr > 1.15:
                    return None

                target_info = ce_info if opt_type == "CE" else pe_info
                osym = str(ce_row.iloc[0]["SEM_CUSTOM_SYMBOL"] if opt_type == "CE" else pe_row.iloc[0]["SEM_CUSTOM_SYMBOL"])
                prem = float(target_info.get("last_price", 0) or 0)
                if prem >= 20.0:
                    return osym, strike_pcr, round(prem, 2), round(prem * 0.82, 2), round(prem * 1.15, 2), round(prem * 1.30, 2), round(prem * 1.50, 2)
    except Exception:
        pass
    return None

def scan_all_55_iceberg_with_oc():
    if "prev_ticks" not in st.session_state:
        st.session_state["prev_ticks"] = {}
    if "ice_streak" not in st.session_state:
        st.session_state["ice_streak"] = {}

    f55 = [
        "HDFCBANK", "RELIANCE", "ICICIBANK", "INFY", "TCS", "BAJFINANCE", "BHARTIARTL",
        "TATASTEEL", "HINDALCO", "SBIN", "AXISBANK", "LT", "BANDHANBNK", "KOTAKBANK",
        "ITC", "SUNPHARMA", "MARUTI", "TITAN", "ADANIENT", "ADANIPORTS", "NTPC",
        "POWERGRID", "ONGC", "COALINDIA", "JSWSTEEL", "ULTRACEMCO", "GRASIM", "BAJAJFINSV",
        "HCLTECH", "WIPRO", "TECHM", "TATAMOTORS", "EICHERMOT", "HEROMOTOCO", "DRREDDY",
        "CIPLA", "DIVISLAB", "APOLLOHOSP", "INDUSINDBK", "PNB", "BANKBARODA", "CANBK",
        "DLF", "HAL", "BEL", "BHEL", "TRENT", "ZOMATO", "JIOFIN", "VEDL", "SAIL",
        "NMDC", "IRCTC", "CHOLAFIN", "M" + chr(38) + "M"
    ]
    eq_m, _ = load_dhan_masters()
    nse_ids = {k: eq_m[k] for k in f55 if k in eq_m}
    id_rev = {v: k for k, v in nse_ids.items()}
    alerts, live_radar = [], []
    if not nse_ids:
        return alerts, pd.DataFrame()
    try:
        q = dhan.quote_data(securities={"NSE_EQ": list(nse_ids.values())[:55]})
        if q.get("status") == "success":
            eq_d = q.get("data", {}).get("data", q.get("data", {})).get("NSE_EQ", {})
            for sid_s, info in eq_d.items():
                sym = id_rev.get(int(sid_s), str(sid_s))
                ltp = float(info.get("last_price", 0) or 0)
                vol = int(info.get("volume", 0) or 0)
                ohlc = info.get("ohlc", {})
                opn = float(ohlc.get("open", ltp) or ltp)
                tbq = int(info.get("buy_quantity", 0) or 0)
                tsq = int(info.get("sell_quantity", 0) or 0)
                dp = info.get("depth", {})
                tb1 = int(dp.get("buy", [{}])[0].get("quantity", 0) or 0) if dp.get("buy") else 0
                ts1 = int(dp.get("sell", [{}])[0].get("quantity", 0) or 0) if dp.get("sell") else 0

                prev_ltp, prev_vol = st.session_state["prev_ticks"].get(sym, (ltp, vol))
                vol_delta = max(0, vol - prev_vol)
                tick_move_pct = abs((ltp - prev_ltp) / max(1.0, prev_ltp)) * 100
                st.session_state["prev_ticks"][sym] = (ltp, vol)

                true_buy_ice = (vol_delta > max(25000, ts1 * 5) and tick_move_pct <= 0.07 and imb >= 20)
                true_sell_ice = (vol_delta > max(25000, tb1 * 5) and tick_move_pct <= 0.07 and imb <= -20)

                pct_m = ((ltp - opn) / max(1.0, opn)) * 100
                imb = round(((tbq - tsq) / max(1, (tbq + tsq))) * 100, 1)

                status_tag = "WATCHING"
                if true_buy_ice or (-0.25 <= pct_m <= 0.45 and (imb >= 32 or (tb1 > ts1 * 3.5 and tb1 > 2000))):
                    status_tag = "BUY ICEBERG ZONE"
                    ict_ok, ict_tag = check_ict_silver_bullet_and_structure(int(sid_s), sym, "CE", False)
                    oc_res = verify_option_chain_and_get_levels(sym, ltp, "CE") if ict_ok else None
                    if oc_res:
                        osym, spcr, oent, osl, ot1, ot2, ot3 = oc_res
                        tag = f"ICT:{ict_tag} | ICEBERG"
                        status_tag = "CONFIRMED BUY CE"
                        alerts.append((f"{osym} [{tag} | ExecVol:{vol_delta:,} | OB:{imb:+.1f}% | PCR:{spcr}]", "ICEBERG BUY + OC CONFIRMED -> BUY CE", oent, osl, ot1, ot2, ot3))
                elif true_sell_ice or (-0.45 <= pct_m <= 0.25 and (imb <= -32 or (ts1 > tb1 * 3.5 and ts1 > 2000))):
                    status_tag = "SELL ICEBERG ZONE"
                    ict_ok, ict_tag = check_ict_silver_bullet_and_structure(int(sid_s), sym, "PE", False)
                    oc_res = verify_option_chain_and_get_levels(sym, ltp, "PE") if ict_ok else None
                    if oc_res:
                        osym, spcr, oent, osl, ot1, ot2, ot3 = oc_res
                        tag = f"ICT:{ict_tag} | ICEBERG"
                        status_tag = "CONFIRMED BUY PE"
                        alerts.append((f"{osym} [{tag} | ExecVol:{vol_delta:,} | OB:{imb:+.1f}% | PCR:{spcr}]", "ICEBERG SELL + OC CONFIRMED -> BUY PE", oent, osl, ot1, ot2, ot3))

                live_radar.append({
                    "Stock": sym,
                    "LTP": ltp,
                    "Day_Chg%": round(pct_m, 2),
                    "Exec_Vol_30s": vol_delta,
                    "Tick_Move%": round(tick_move_pct, 3),
                    "DOM_Imb%": imb,
                    "Top_Bid_Qty": tb1,
                    "Top_Ask_Qty": ts1,
                    "Iceberg_Status": status_tag
                })
    except Exception:
        pass
    df_rad = pd.DataFrame(live_radar)
    if not df_rad.empty:
        df_rad = df_rad.sort_values(by=["Exec_Vol_30s", "DOM_Imb%"], ascending=[False, False])
    return alerts, df_rad

st.divider()
st.subheader("🧊 LIVE EXCHANGE ICEBERG & SILENT ABSORPTION RADAR (55 F&O Stocks - 30s Tick Delta)")
ice_alerts, df_ice_radar = scan_all_55_iceberg_with_oc()
for lbl, act, oent, osl, ot1, ot2, ot3 in ice_alerts:
    send_mobile_alert(lbl, act, oent, osl, ot1, ot2, ot3, "NSE_TRUE_ICEBERG")

if not df_ice_radar.empty:
    st.dataframe(df_ice_radar, use_container_width=True)
else:
    st.info("Live Iceberg Radar data load ho raha hai (agla 30-second cycle check karein)...")


time.sleep(30)
st.rerun()
