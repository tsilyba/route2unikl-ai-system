import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import FirebaseConfigurationError from './components/FirebaseConfigurationError.js'
import { firebaseConfigError, firebaseErrorKind } from './firebase'

// An invalid Firebase environment or a failed Firebase initialisation (M3D-0B.1) renders only the
// error page: the app, whose pages need Firebase, is never rendered with uninitialised clients.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    {firebaseConfigError ? <FirebaseConfigurationError message={firebaseConfigError} kind={firebaseErrorKind} /> : <App />}
  </StrictMode>,
)
