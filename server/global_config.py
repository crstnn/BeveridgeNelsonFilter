import os
import configparser

config = configparser.ConfigParser()
config.read('config.ini')

if 'IS_PROD' in os.environ:
    print("flask_prod")

    FRED_API_KEY = os.environ['FRED_API_KEY'] if 'FRED_API_KEY' in os.environ else ''

else:  # ON LOCAL
    print("flask_dev")

    localConfig = configparser.ConfigParser()
    localConfig.read('local_config.ini')

    os.environ['R_HOME'] = localConfig['PATH']['R_FOLDER']  # adjust to local R directory
    # must be set before rpy2 import
    # may be only necessary locally

    FRED_API_KEY = localConfig['KEY']['FRED_API_KEY']

import rpy2.robjects as robj
from rpy2.robjects.vectors import FloatVector

FILTER_FILEPATH = config['PATH']['FILTER_FILEPATH']
BNF_PUBLIC_API = config['PATH']['BNF_PUBLIC_API']
BNF_INTERNAL_FUNCTIONS = config['PATH']['BNF_INTERNAL_FUNCTIONS']

FRED_OBS_URL = config['URL']['FRED_OBS_URL']
FRED_INFO_URL = config['URL']['FRED_INFO_URL']

FRED_FREQUENCIES = ('d', 'w', 'bw', 'm', 'q', 'sa', 'a')


def get_limit(name):
    return int(os.environ.get(name, config['LIMITS'][name]))


MAX_RUN_SECONDS = get_limit('MAX_RUN_SECONDS')
QUEUE_WAIT_SECONDS = get_limit('QUEUE_WAIT_SECONDS')
RUNS_PER_HOUR = get_limit('RUNS_PER_HOUR')
RUN_SECONDS_PER_DAY = get_limit('RUN_SECONDS_PER_DAY')
RUN_SECONDS_PER_MONTH = get_limit('RUN_SECONDS_PER_MONTH')
USAGE_DIR = os.environ.get('USAGE_DIR')

APP_VERSION = os.environ.get('APP_VERSION', 'dev')
