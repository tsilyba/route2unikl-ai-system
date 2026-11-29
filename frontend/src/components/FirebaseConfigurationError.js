// frontend/src/components/FirebaseConfigurationError.js
//
// Shown instead of the app when Firebase is not available (M3D-0B.1): the environment was refused
// before Firebase was initialised, or a Firebase SDK step failed afterwards. Either way the app's
// pages, including the signed-in ones, are never rendered. The message names environment variables
// or is a fixed sentence; it never contains a configuration value or the SDK's own error text.
//
// Written with createElement rather than JSX so that the Node test runner can render it
// (firebaseConfigurationError.test.js) without a build step.
import { createElement as h } from 'react';
import { INITIALIZATION_FAILURE } from '../utils/firebaseEnvironment.js';

const TEXT = {
  configuration: {
    intro: 'The frontend Firebase configuration is invalid, so Firebase was not initialised and no connection was made.',
    advice: 'Set VITE_ROUTE2UNIKL_ENV and the matching variables, then restart the dev server or rebuild.',
  },
  initialization: {
    intro: 'Firebase could not be started for the selected environment, so the app was stopped. It does not fall back to another Firebase project.',
    advice: 'Reload the page. If the problem continues, check the frontend environment settings, then restart the dev server or rebuild.',
  },
};

const FirebaseConfigurationError = ({ message, kind }) => {
  const text = kind === INITIALIZATION_FAILURE ? TEXT.initialization : TEXT.configuration;
  return h(
    'main',
    { className: 'flex items-center justify-center min-h-screen bg-gray-50 px-4' },
    h(
      'div',
      { role: 'alert', className: 'max-w-xl w-full bg-white border border-red-200 rounded-2xl p-8 shadow-sm' },
      h('h1', { className: 'text-xl font-bold text-red-700 mb-3' }, 'Route2UniKL cannot start'),
      h('p', { className: 'text-gray-700 mb-4' }, text.intro),
      h(
        'p',
        { className: 'text-sm font-mono text-gray-800 bg-gray-50 border border-gray-200 rounded-lg p-3 break-words' },
        message,
      ),
      h('p', { className: 'text-sm text-gray-500 mt-4' }, text.advice),
    ),
  );
};

export default FirebaseConfigurationError;
