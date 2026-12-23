import React from 'react';
import './styles/index.css';
import App from './App';
import reportWebVitals from './reportWebVitals';
import {wakeServer} from './utils/utils';

import {createRoot} from 'react-dom/client';
import {HashRouter} from 'react-router-dom';

wakeServer();

const container = document.getElementById('root');
const root = createRoot(container);
root.render(
    <React.StrictMode>
        <HashRouter future={{v7_startTransition: true}}>
            <App/>
        </HashRouter>
    </React.StrictMode>
);

// If you want to start measuring performance in your app, pass a function
// to log results (for example: reportWebVitals(console.log))
// or send to an analytics endpoint. Learn more: https://bit.ly/CRA-vitals
reportWebVitals();
