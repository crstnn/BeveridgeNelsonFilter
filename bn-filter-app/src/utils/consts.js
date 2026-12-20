// ordering must align with `MODEL_PARAMS`
export const MODEL_QUERY_PARAMS = [
    'm',
    'sd',
    'ed',
    'f',
    'd',
    'ds',
    'dm',
    'ib',
    'rw',
    'dci',
    'daci',
    'dst',
    'dcy',
    't',
];

// ordering must align with `MODEL_QUERY_PARAMS`
export const MODEL_PARAMS = [
    'mnemonic',
    'startDateFRED',
    'endDateFRED',
    'frequencyFRED',
    'delta',
    'deltaSelect',
    'demean',
    'iterativeBackcasting',
    'rollingWindow',
    'displayConfInterval',
    'displayAdjustedConfInterval',
    'displaySeriesAndTrend',
    'displayCycle',
    'transform',
];

// ordering must align with `TRANSFORMATION_PARAMS`
export const TRANSFORMATION_QUERY_PARAMS = [
    'pc',
    'dc',
    'tl',
];

// ordering must align with `TRANSFORMATION_QUERY_PARAMS`
export const TRANSFORMATION_PARAMS = [
    'pCode',
    'dCode',
    'takeLog',
];


export const NO_TRANSFORMATION_KEY_VALUES = {
    'pCode': 'np',
    'dCode': 'nd',
    'takeLog': false,
};

export const PARAMETERS_STEP = 3;
export const LOADING_STEP = 4;

export const FRED = 'FRED';
export const USER = 'USER';

// The commit this build was made from (set by the deploy workflow), or 'dev'.
export const APP_VERSION = (process.env.REACT_APP_COMMIT || 'dev').slice(0, 7);
