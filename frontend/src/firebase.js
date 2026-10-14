import { initializeApp } from 'firebase/app'
import { GoogleAuthProvider, getAuth, onAuthStateChanged, signInWithPopup, signOut } from 'firebase/auth'
import { FIREBASE_CONFIG, isFirebaseConfigured } from './config'

const auth = isFirebaseConfigured() ? getAuth(initializeApp(FIREBASE_CONFIG)) : null

export const signInWithGoogle = () => signInWithPopup(auth, new GoogleAuthProvider())
export const signOutUser = () => signOut(auth)

// the sign-in token the gateway checks. Firebase renews it by itself, refresh forces a new one.
export const idToken = (refresh = false) => auth?.currentUser?.getIdToken(refresh) ?? Promise.resolve(null)

export function watchUser(callback) {
  if (!auth) {
    callback(null)
    return () => {}
  }
  return onAuthStateChanged(auth, callback)
}
