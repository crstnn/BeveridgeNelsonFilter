"""Checks a running server: python smoke_test.py http://localhost:8000"""
import csv
import json
import math
import sys
import time
import urllib.error
import urllib.request

BASE_URL = sys.argv[1]
PARAMS = "window=40&delta_select=2&delta=0.01&ib=true&demean=idm&transform=true&p_code=p1&d_code=nd&take_log=true"


def run_filter(series, params=PARAMS):
    request = urllib.request.Request(f"{BASE_URL}/bnf/user-specified-time-series?{params}",
                                     json.dumps({"processed_y": series}).encode(),
                                     {"Content-Type": "application/json"})
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status, body = response.status, json.load(response)
    except urllib.error.HTTPError as e:
        status, body = e.code, {}
    print(status, f"{time.time() - start:.1f}s", "delta", body.get("delta"), "last cycle", body.get("cycle", [None])[-1])
    return status, body


with open("BN_filter_R/USGDP_updated.csv") as f:
    gdp = [float(row[-1]) for row in csv.reader(f)]

# never finishes without the time limit
endless = [100 + i * 0.8 + 3 * math.sin(i / 5) + ((i * 37) % 11) / 10 for i in range(120)]

status, before = run_filter(gdp)
assert status == 200 and len(before["cycle"]) == len(gdp)
assert run_filter(endless)[0] == 504
assert run_filter(gdp) == (200, before)

# without backcasting, everything but the first observation gets an estimate (idm needs backcasting)
for demean in ("nd", "sm", "dm"):
    for delta_select in (0, 1, 2):
        status, result = run_filter(gdp, f"window=40&delta_select={delta_select}&delta={0.01 if delta_select else 0.05}"
                                         f"&ib=false&demean={demean}&transform=true&p_code=p1&d_code=nd&take_log=true")
        assert status == 200, (demean, delta_select)
        for name in ("cycle", "trend", "cycle_ci"):
            assert len(result[name]) == len(gdp) and result[name][0] is None and None not in result[name][1:]
