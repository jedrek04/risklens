import { API_URL } from './config'
import { idToken } from './firebase'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// turns what the server said into a sentence a person can act on
export function friendlyError(status, body) {
  if (status === 400 && typeof body?.detail === 'string') return body.detail
  if (status === 422) return 'Some input is not valid. Check the weights and the model settings.'
  if (status === 401) return 'Your sign-in has expired. Please sign in again.'
  if (status === 403) return 'This account is not on the access list.'
  return 'The server had a problem. Please try again.'
}

const send = async (path, method, body, refresh) => {
  const token = await idToken(refresh)
  return fetch(`${API_URL}${path}`, {
    method,
    headers: { ...(token && { Authorization: `Bearer ${token}` }), ...(body && { 'Content-Type': 'application/json' }) },
    body: body && JSON.stringify(body),
  })
}

async function call(path, method, body) {
  const started = performance.now()
  let response

  try {
    response = await send(path, method, body, false)
    // an old token can be refused, so try once more with a fresh one
    if (response.status === 401) response = await send(path, method, body, true)
  } catch {
    throw new ApiError('Cannot reach the server. Check your connection.', 0)
  }

  if (!response.ok) {
    const detail = await response.json().catch(() => null)
    throw new ApiError(friendlyError(response.status, detail), response.status)
  }

  return { data: await response.json(), seconds: (performance.now() - started) / 1000 }
}

export const fetchMe = () => call('/me', 'GET')
export const fetchRisk = (request) => call('/risk/portfolio', 'POST', request)
export const fetchAnomalies = (request) => call('/risk/anomalies', 'POST', { portfolio: request.portfolio })
export const fetchSentiment = (request) => call('/risk/sentiment', 'POST', { portfolio: request.portfolio })
export const fetchReport = ({ portfolio, risk, anomalies, sentiment }) =>
  call('/risk/report', 'POST', { portfolio, risk, anomalies, sentiment })
