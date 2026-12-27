import { useEffect, useState } from 'react'
import type { SyntheticEvent } from 'react'
import { api, setToken } from './api'

const ALLERGENS = ['dairy', 'gluten', 'soy', 'peanut', 'tree_nut', 'egg', 'shellfish']
const DIETS = ['veg', 'jain', 'eggetarian', 'nonveg']
const INPUT = 'w-full rounded border border-gray-300 p-2'

export default function AuthForm({ onLogin }: { onLogin: () => void }) {
  const [isSignup, setIsSignup] = useState(false)
  const [cities, setCities] = useState<string[]>([])
  const [allergens, setAllergens] = useState<string[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api<string[]>('/cities').then(setCities).catch(() => setError('Backend not reachable'))
  }, [])

  function toggle(name: string) {
    setAllergens((list) =>
      list.includes(name) ? list.filter((a) => a !== name) : [...list, name],
    )
  }

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault() // stop the browser from reloading the page
    setError('')
    setBusy(true)
    const form = Object.fromEntries(new FormData(event.currentTarget))
    const body = isSignup ? { ...form, budget: Number(form.budget), allergens } : form
    try {
      const data = await api<{ token: string }>(isSignup ? '/signup' : '/login', 'POST', body)
      setToken(data.token)
      onLogin()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="mt-6 space-y-3">
      <h2 className="text-xl font-semibold">{isSignup ? 'Sign up' : 'Log in'}</h2>
      <input name="email" type="email" placeholder="Email" required className={INPUT} />
      <input name="password" type="password" placeholder="Password" required
             minLength={isSignup ? 8 : undefined} className={INPUT} />

      {isSignup && (
        <>
          <input name="name" placeholder="Name" required className={INPUT} />
          <select name="city" required className={INPUT}>
            {cities.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select name="diet" className={INPUT}>
            {DIETS.map((d) => <option key={d}>{d}</option>)}
          </select>
          <fieldset className="flex flex-wrap gap-3">
            <legend className="mb-1">Allergies</legend>
            {ALLERGENS.map((a) => (
              <label key={a} className="flex items-center gap-1">
                <input type="checkbox" checked={allergens.includes(a)} onChange={() => toggle(a)} />
                {a.replace('_', ' ')}
              </label>
            ))}
          </fieldset>
          <input name="budget" type="number" min="1" placeholder="Budget per dish (₹)"
                 required className={INPUT} />
          <input name="address" placeholder="Address" required className={INPUT} />
        </>
      )}

      {error && <p className="text-red-600">{error}</p>}
      <button disabled={busy} className="w-full rounded bg-orange-600 p-2 text-white disabled:opacity-50">
        {busy ? 'Please wait...' : isSignup ? 'Create account' : 'Log in'}
      </button>
      <button type="button" className="text-orange-700 underline"
              onClick={() => { setIsSignup(!isSignup); setError('') }}>
        {isSignup ? 'I already have an account' : 'Create a new account'}
      </button>
    </form>
  )
}