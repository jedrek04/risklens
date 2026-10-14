import { useState } from 'react'
import useAnalysis from './hooks/useAnalysis'
import useAuth from './hooks/useAuth'
import TopBar from './components/TopBar'
import { DEFAULT_SETTINGS } from './config'
import { toRequestPortfolio } from './lib/portfolio'
import AnalysisPage from './pages/AnalysisPage'
import BuildPage from './pages/BuildPage'
import ReportPage from './pages/ReportPage'

export default function App() {
  const auth = useAuth()
  const [step, setStep] = useState('build')
  const [items, setItems] = useState([])
  const [settings, setSettings] = useState(DEFAULT_SETTINGS)
  const analysis = useAnalysis()

  const calculate = () => {
    analysis.start(
      { portfolio: toRequestPortfolio(items), days: settings.days, horizon: settings.horizon, n_sim: settings.simulations },
      items,
    )
    setStep('analyse')
  }

  const generate = () => {
    if (analysis.report.status === 'idle') analysis.generateReport()
    setStep('report')
  }

  if (auth.status === 'loading') return null

  if (auth.status === 'signedOut') {
    return (
      <main className="center-page">
        <h1>RiskLens</h1>
        {auth.configured ? (
          <button className="btn primary" onClick={auth.signIn}>Sign in with Google</button>
        ) : (
          <p className="note warn">Sign-in is not set up yet. Paste the Firebase settings into src/config.js (see the README).</p>
        )}
        {auth.error && <p className="note warn">{auth.error}</p>}
      </main>
    )
  }

  return (
    <>
      <TopBar step={step} enabled={{ build: true, analyse: analysis.request !== null, report: analysis.risk.status === 'ok' }} onStep={setStep} email={auth.user.email} onSignOut={auth.signOut} />
      {step === 'build' && (
        <BuildPage items={items} settings={settings} onItems={setItems} onSettings={setSettings} onCalculate={calculate} />
      )}
      {step === 'analyse' && <AnalysisPage analysis={analysis} onGenerate={generate} />}
      {step === 'report' && <ReportPage analysis={analysis} />}
    </>
  )
}
