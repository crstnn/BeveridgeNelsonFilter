from functools import wraps

from flask import Flask, jsonify, request
from flask_cors import CORS

from global_config import *
from limits import RateLimiter, RunSlot, RunSlotBusy, UsageBudget
from python_to_r_interface.Bnf import *
from python_to_r_interface.FREDTimeSeries import *
from python_to_r_interface.FREDTimeSeriesInfo import FREDTimeSeriesInfo
from python_to_r_interface.TestTimeSeries import *

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024
cors = CORS(app, resources={
    r"/*": {
        "origins": ["http://localhost:3000",
                    "https://crstnn.github.io",
                    "https://bnfiltering.com"]
    }
})


# Design note: lightweight backend validation as the majority of validation is done in frontend

def get_r_inst():
    r = robj.r
    r.source(FILTER_FILEPATH + BNF_INTERNAL_FUNCTIONS)
    r.source(FILTER_FILEPATH + BNF_PUBLIC_API)
    return r


R = get_r_inst()

rate_limiter = RateLimiter(RUNS_PER_HOUR)
usage = UsageBudget(RUN_SECONDS_PER_DAY, RUN_SECONDS_PER_MONTH, USAGE_DIR)
run_slot = RunSlot(QUEUE_WAIT_SECONDS, usage)


def get_fred_abbr():
    return request.args.get("fred_abbr")


def get_fred_params():
    fred_abbr = get_fred_abbr()
    freq = request.args.get("freq")
    obs_start = request.args.get("obs_start")
    obs_end = request.args.get("obs_end")

    return fred_abbr, freq, obs_start, obs_end


def get_bnf_params():
    delta_select = int(request.args.get("delta_select"))

    delta = float(request.args.get("delta"))

    ib = request.args.get("ib") == "true"
    demean = request.args.get("demean")

    window_arg = request.args.get("window", None)
    window = None if window_arg is None else int(window_arg)

    outliers_for_se_arg = request.args.get("outliers_for_se", None)
    outliers_for_se = None if outliers_for_se_arg is None else [int(i) for i in outliers_for_se_arg.split(',')]

    return window, delta_select, delta, ib, demean, outliers_for_se


def handle_series_transformation_params(series):
    if request.args.get("transform") == "true":
        series.set_transformation(d_code=request.args.get("d_code"),
                                  p_code=request.args.get("p_code"),
                                  take_log=request.args.get("take_log") == "true")


def get_client_ip():
    # Heroku and Cloud Run add the caller's address last; anything before it can be made up
    return request.headers.get("X-Forwarded-For", "").split(",")[-1].strip() or request.remote_addr


def limit_runs(endpoint):
    @wraps(endpoint)
    def wrapper(*args, **kwargs):
        if reason := usage.check():
            return jsonify(error=reason), 503

        allowed, retry_after = rate_limiter.allow(get_client_ip())
        if not allowed:
            message = f"You have reached the limit of {rate_limiter.per_hour} runs an hour. Try again in {-(-retry_after // 60)} min."
            return jsonify(error=message), 429, {"Retry-After": retry_after}

        return endpoint(*args, **kwargs)

    return wrapper


@app.errorhandler(RunSlotBusy)
def handle_busy(_):
    return jsonify(error="The server is busy. Try again in a few seconds."), 503


@app.errorhandler(BNFTimeoutError)
def handle_bnf_timeout(_):
    return jsonify(error="The filter took too long to run"), 504


@app.route('/')
def index():
    return "alive"


@app.route('/health')
def health():
    return jsonify(version=APP_VERSION, usage=usage.snapshot())


@app.route('/fred-time-series', methods=['GET'])
def fred_time_series():
    fred_series = FREDTimeSeriesInfo(get_fred_abbr())

    return jsonify(fred_series.get_information_dict())


@app.route('/bnf/fred-time-series', methods=['POST'])
@limit_runs
def bnf_fred_time_series():
    fred_series = FREDTimeSeries(*get_fred_params())
    handle_series_transformation_params(fred_series)

    with run_slot.hold():
        bnf = BNF(fred_series, R, *get_bnf_params())
        bnf.run()

    return jsonify(fred_series.get_series_dict() | bnf.get_result_dict())


@app.route('/bnf/user-specified-time-series', methods=['POST'])
@limit_runs
def bnf_user_specified_time_series():
    series = [float(i) for i in request.get_json()["processed_y"]]
    user_series = TimeSeries(series)
    handle_series_transformation_params(user_series)

    with run_slot.hold():
        bnf = BNF(user_series, R, *get_bnf_params())
        bnf.run()

    return jsonify(user_series.get_series_dict() | bnf.get_result_dict())


@app.route('/bnf/test-time-series', methods=['POST'])
def bnf_test_time_series():
    us_gdp = TestTimeSeries()  # default GDPC1
    us_gdp.set_transformation_defaults()

    bnf = BNF(us_gdp, R, window=40, delta_select=2, delta=0.05, ib=True, demean="dm")
    bnf.run()

    res = jsonify(bnf.get_result_dict())

    return res
