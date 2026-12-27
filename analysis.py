"""Run: python analysis.py <folder with raw CSVs>. Builds data/orders.parquet and prints all report numbers."""
import sys, os, duckdb, numpy as np, pandas as pd
from scipy import stats
here = os.path.dirname(os.path.abspath(__file__))
sql = open(f"{here}/queries.sql").read()
os.chdir(sys.argv[1]); c = duckdb.connect(); c.execute(sql)

# order-level table for the dashboard; store-night cost spread over that store-night's orders
d = c.execute("""
SELECT o.order_id, o.customer_id, o.store_id, o.city_clean AS city, o.ist, o.gmv, o.refund, o.band, o.discount, o.delivery_fee, k.rider_cost_per_order AS rider_cost,
  CASE WHEN hour(ist)<4 THEN '00-04' WHEN hour(ist)<6 THEN '04-06' WHEN hour(ist)<22 THEN '06-22' ELSE '22-24' END AS hour_band,
  date_diff('day', DATE '2026-08-03', ist::DATE)//7+1 AS week, e.experiment_group AS grp, o.since_launch,
  (delivered_minutes<=promised_minutes)::INT AS on_time,
  0.22*(gmv-discount)+delivery_fee-k.rider_cost_per_order-7 AS cm_variable,
  CASE WHEN since_launch AND band='night' THEN 2300.0/count(*) OVER (PARTITION BY store_id, ist::DATE, band, since_launch) ELSE 0 END AS store_cost
FROM o JOIN read_csv('cost_rider_by_hour.csv') k ON k.hour=hour(o.ist)
LEFT JOIN read_csv('experiment_assignment.csv') e USING (customer_id)""").df()
d["cm"] = d.cm_variable - d.store_cost
c.execute(f"COPY d TO '{here}/data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)")

print("== data quality")
print(c.execute("""SELECT (SELECT count(*) FROM raw) raw_rows, (SELECT count(*) FROM dedup) after_dedup,
 (SELECT count(*) FROM dedup WHERE is_test) test_rows, (SELECT count(*) FROM dedup WHERE status='CANCELLED' AND NOT is_test) cancelled,
 (SELECT count(*) FROM dedup WHERE status='REFUNDED' AND NOT is_test) refunds, (SELECT count(*) FROM o) delivered,
 (SELECT count(DISTINCT city) FROM raw) city_before, (SELECT count(*) FROM raw WHERE city NOT IN ('Mumbai','Bengaluru','Gurugram','Hyderabad')) city_rows_fixed,
 (SELECT count(*) FROM raw WHERE is_test) raw_test""").df().T)

s = d[d.since_launch]
print("== margin hour band x city")
t = s.groupby(["hour_band","city"]).cm.mean().unstack(); t["All"] = s.groupby("hour_band").cm.mean(); print(t.round(2))
print(s.groupby("hour_band")[["cm_variable","store_cost","cm"]].mean().round(2), s.groupby("hour_band").size())

# experiment: one row per assigned user
u = c.execute("SELECT customer_id, experiment_group grp FROM read_csv('experiment_assignment.csv')").df().set_index("customer_id")
cu = c.execute("SELECT customer_id, city FROM read_csv('customers.csv')").df().set_index("customer_id"); u["city"] = cu.city
pre, post = d[~d.since_launch], s; night = post[post.band=="night"]; day = post[post.band=="day"]
def per(x, col=None):
    g = x.groupby("customer_id"); v = g.size() if col is None else g[col].sum()
    return v.reindex(u.index).fillna(0)
u["pre_orders"] = per(pre); u["pre_gmv"] = per(pre,"gmv")
u["night_conv"] = (per(night)>0).astype(float); u["night_orders"] = per(night); u["day_orders"] = per(day); u["orders"] = per(post)
u["night_cm"] = per(night,"cm_variable"); u["total_cm"] = per(post,"cm")
f, k = u[u.grp=="free_delivery"], u[u.grp=="control"]
print("== balance"); print("n", len(f), len(k), "SRM p", stats.chisquare([len(f),len(k)]).pvalue)
for m in ["pre_orders","pre_gmv"]: print(m, f[m].mean(), k[m].mean(), "p", stats.ttest_ind(f[m],k[m],equal_var=False).pvalue)
x = pd.crosstab(u.city,u.grp); print(x, "city p", stats.chi2_contingency(x).pvalue)
def show(name, a, b, se):
    diff = a-b; p = 2*stats.norm.sf(abs(diff/se))
    print(f"{name}: free {a:.4f} control {b:.4f} diff {diff:.4f} CI [{diff-1.96*se:.4f}, {diff+1.96*se:.4f}] lift {100*diff/b:.2f}% p {p:.2g}")
print("== effects")
for m in ["night_conv","night_orders","day_orders","orders","night_cm","total_cm"]:
    show(m, f[m].mean(), k[m].mean(), np.sqrt(f[m].var()/len(f)+k[m].var()/len(k)))
# AOV and margin per order: ratio metrics, delta-method SE clustered on user
for name, x, col in [("night_aov",night,"gmv"),("night_cm_per_order",night,"cm_variable"),("night_cm_full",night,"cm")]:
    r = []
    for g in ["free_delivery","control"]:
        idx = u.index[u.grp==g]; y = per(x,col).loc[idx]; n = per(x).loc[idx]; R = y.sum()/n.sum()
        r.append((R, (y-R*n).var()/len(idx)/n.mean()**2))
    show(name, r[0][0], r[1][0], np.sqrt(r[0][1]+r[1][1]))
print("== weekly night orders per user")
for w,x in night.groupby("week"):
    n = per(x); a, b = n[u.grp=="free_delivery"], n[u.grp=="control"]
    se = np.sqrt((a.var()/len(a))/b.mean()**2 + a.mean()**2*(b.var()/len(b))/b.mean()**4)
    print(w, round(100*(a.mean()/b.mean()-1),2), "+/-", round(196*se,2), round(a.mean(),4), round(b.mean(),4))
print("== bonus: pre-launch orders per user, night users vs others", u[u.night_orders>0].pre_orders.mean(), u[u.night_orders==0].pre_orders.mean(),
      "post day", u[u.night_orders>0].day_orders.mean(), u[u.night_orders==0].day_orders.mean())

print("== scenario: everyone pays the night fee (from control group)")
ctl = night[night.grp=="control"]; scale = len(u)/len(k); nn = night.ist.dt.normalize().nunique()
for city in ["All","Bengaluru","Mumbai","Gurugram","Hyderabad"]:
    x = ctl if city=="All" else ctl[ctl.city==city]; stores = 16 if city=="All" else 4
    n = len(x)*scale/(stores*nn); v = x.cm_variable.mean()
    print(city, "orders/store-night", round(n,1), "variable", round(v,2), "break-even", round(2300/v,1), "cm/order", round(v-2300/n,2))
# bonus: 4-week forecast = weekday mean of last 4 weeks; backtest on the 4 weeks before
daily = night.groupby(night.ist.dt.normalize()).size()
def fc(train, dates): m = train.groupby(train.index.dayofweek).mean(); return pd.Series(m.loc[dates.dayofweek].values, index=dates)
test = daily.iloc[-28:]; mape = (abs(fc(daily.iloc[-56:-28], test.index)-test)/test).mean()
future = pd.date_range(daily.index[-1]+pd.Timedelta(days=1), periods=28); p = fc(daily.iloc[-28:], future)
p.rename("night_orders").to_csv(f"{here}/data/night_forecast.csv", index_label="date")
print("== forecast MAPE", round(100*mape,2), "weekly", [round(p.iloc[i:i+7].sum()) for i in range(0,28,7)], "actual weekly", night.groupby("week").size().to_dict())

print("== margin build-up per order")
w = s.assign(goods_margin=0.22*(s.gmv-s.discount), packaging=7.0)
print(w.groupby("band")[["gmv","discount","goods_margin","delivery_fee","rider_cost","packaging","store_cost","cm"]].mean().round(2).T)
