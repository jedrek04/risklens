import { useCallback, useEffect, useState } from 'react'
import { fetchMe } from '../api'
import { isFirebaseConfigured } from '../config'
import { signInWithGoogle, signOutUser, watchUser } from '../firebase'

// Google sign-in plus the access check. status is loading, signedOut or signedIn.
// a person who signs in but is not on the access list is signed straight out again, with the reason in `error`.
export default function useAuth() {
  const [state, setState] = useState({ status: 'loading', user: null })
  const [error, setError] = useState(null)

  useEffect(
    () =>
      watchUser(async (user) => {
        if (!user) return setState({ status: 'signedOut', user: null })

        setState({ status: 'loading', user: null })
        try {
          await fetchMe()
          setState({ status: 'signedIn', user })
        } catch (e) {
          setError(e.message)
          await signOutUser()
        }
      }),
    [],
  )

  const signIn = useCallback(async () => {
    setError(null)
    try {
      await signInWithGoogle()
    } catch (e) {
      // closing the window is not an error worth showing
      if (e.code !== 'auth/popup-closed-by-user' && e.code !== 'auth/cancelled-popup-request') {
        setError(`Sign-in did not work (${e.code ?? 'unknown error'}). Please try again.`)
      }
    }
  }, [])

  return { ...state, error, configured: isFirebaseConfigured(), signIn, signOut: signOutUser }
}
