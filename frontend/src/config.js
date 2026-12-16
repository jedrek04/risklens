export const MAX_ASSETS = 12

export const DEFAULT_SETTINGS = { horizon: 10, simulations: 10000, days: 730 }

export const LIMITS = {
  horizon: { min: 1, max: 90, label: 'Horizon (days)' },
  simulations: { min: 1000, max: 100000, label: 'Simulations' },
  days: { min: 150, max: 4000, label: 'History (days)' },
}

// the website and the API share one address: the gateway serves the pages and forwards /api (see backend/gateway).
// in development the Vite dev server forwards /api to the deployed gateway (see vite.config.js).
export const API_URL = import.meta.env.VITE_API_URL ?? '/api'

export const HORIZON_CHOICES = [10, 30, 90]

export const SURVEY_URL = 'https://forms.gle/qqokrYvoGyoDJiU7A'

// Firebase web app settings. these are public identifiers, not secrets.
// Firebase console > Project settings > Your apps > Web app > SDK setup and configuration
export const FIREBASE_CONFIG = {
  apiKey: 'AIzaSyDq1TAT_7zP9LBT0AYNI1Ij36e1j7ckpUg',
  authDomain: 'risklens-498721.firebaseapp.com',
  projectId: 'risklens-498721',
  appId: '1:935079797801:web:2f7938d03e97d87b63a838',
}

export const isFirebaseConfigured = () => Boolean(FIREBASE_CONFIG.apiKey && FIREBASE_CONFIG.appId)
