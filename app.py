import pandas as pd, streamlit as st
st.set_page_config("Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    return pd.read_parquet("data/orders.parquet")
d = load()
st.title("Zippto Night Owl: do late-night orders make money?")

def pick(label, col):
    opts = sorted(d[col].dropna().unique())
    return st.sidebar.multiselect(label, opts, default=opts)
city, band, grp = pick("City", "city"), pick("Hour band (IST)", "hour_band"), pick("Experiment group", "grp")
lo, hi = st.sidebar.slider("Week (9 = night launch)", 1, 16, (9, 16))
f = d[d.city.isin(city) & d.hour_band.isin(band) & d.grp.isin(grp) & d.week.between(lo, hi)]
if f.empty:
    st.warning("No orders match these filters."); st.stop()

def summary(x, by):
    g = x.groupby(by)
    t = g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
              margin_per_order=("cm", "mean"), on_time_pct=("on_time", "mean"))
    per_cust = x.groupby([by, "customer_id"]).size()
    t["repeat_pct"] = (per_cust >= 2).groupby(level=0).mean() * 100
    t["on_time_pct"] *= 100
    return t.round(2)

n = f.groupby("customer_id").size()
for col, (label, value) in zip(st.columns(6), [
        ("Orders", f"{len(f):,}"), ("GMV", f"₹{f.gmv.sum()/1e7:.2f} cr"), ("AOV", f"₹{f.gmv.mean():.0f}"),
        ("Margin / order", f"₹{f.cm.mean():.2f}"), ("Repeat rate", f"{(n >= 2).mean():.1%}"),
        ("On-time", f"{f.on_time.mean():.1%}")]):
    col.metric(label, value)
st.caption("Margin excludes refunds (cost-sheet formula). Night store cost is spread over each store-night's orders. "
           "Repeat rate: customers with 2+ orders within the current selection.")

st.subheader("Margin build-up per order")
b = f.assign(goods_margin=0.22*(f.gmv-f.discount), packaging=7.0)
st.dataframe(b.groupby("band")[["gmv","discount","goods_margin","delivery_fee","rider_cost","packaging","store_cost","cm"]].mean().round(2).T, width="stretch")

st.subheader("Experiment: night orders per assigned user, by week (all cities)")
users = {"free_delivery": 21098, "control": 20902}
e = d[d.since_launch & (d.band == "night")].groupby(["week", "grp"]).size().unstack()
st.line_chart(e / pd.Series(users))

st.subheader("Weekly trend")
w = summary(f, "week")
for col, m in zip(st.columns(3), ["orders", "margin_per_order", "on_time_pct"]):
    col.caption(m); col.line_chart(w[m])

st.subheader("Drill down: city → store → orders")
st.dataframe(summary(f, "city"), width="stretch")
c = st.selectbox("City", sorted(f.city.unique()))
fc = f[f.city == c]
st.dataframe(summary(fc, "store_id"), width="stretch")
s = st.selectbox("Store", sorted(fc.store_id.unique()))
st.dataframe(fc[fc.store_id == s].sort_values("ist", ascending=False)
             [["order_id", "ist", "hour_band", "grp", "gmv", "refund", "cm", "on_time"]].head(500),
             width="stretch", hide_index=True)

st.subheader("Hour band and experiment group")
st.dataframe(summary(f, "hour_band"), width="stretch")
st.dataframe(summary(f, "grp"), width="stretch")

st.subheader("Night demand forecast, next 4 weeks (all cities, unfiltered)")
st.line_chart(pd.read_csv("data/night_forecast.csv", index_col="date"))
st.caption("Weekday average of the last 4 weeks. Backtest error (MAPE) on the final 4 weeks: 5.7%.")
