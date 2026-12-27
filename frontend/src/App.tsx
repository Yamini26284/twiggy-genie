import { useEffect, useState } from 'react'

export default function App() {
  const [status, setStatus] = useState('checking...')

  useEffect(() => {
    fetch('/backend/health')
      .then((res) => res.json())
      .then((data) => setStatus(data.status))
      .catch(() => setStatus('not reachable'))
  }, [])

  return (
    <main className="mx-auto max-w-md p-8">
      <h1 className="text-3xl font-bold text-orange-600">Twiggy Genie</h1>
      <p className="mt-4 text-gray-700">Backend: {status}</p>
    </main>
  )
}