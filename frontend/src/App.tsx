import { useEffect, useState } from 'react'
import AuthForm from './AuthForm'
import ProfileForm from './ProfileForm'
import { api, getToken, setToken } from './api'
import type { Profile } from './api'

export default function App() {
  const [loggedIn, setLoggedIn] = useState(getToken() !== null)
  const [profile, setProfile] = useState<Profile | null>(null)

  useEffect(() => {
    if (!loggedIn) return
    api<Profile>('/profile')
      .then(setProfile)
      .catch(() => { setToken(null); setLoggedIn(false) })
  }, [loggedIn])

  async function logout() {
    await api('/logout', 'POST').catch(() => {})
    setToken(null)
    setProfile(null)
    setLoggedIn(false)
  }

  return (
    <main className="mx-auto max-w-md p-8">
      <h1 className="text-3xl font-bold text-orange-600">Twiggy Genie</h1>
      {!loggedIn && <AuthForm onLogin={() => setLoggedIn(true)} />}
      {loggedIn && profile && (
        <div className="mt-6 space-y-3">
          <p>Hello, {profile.name} ({profile.city}, {profile.diet})</p>
          <ProfileForm profile={profile} onSaved={setProfile} />
          <button onClick={logout} className="rounded border border-gray-300 px-4 py-2">
            Log out
          </button>
        </div>
      )}
    </main>
  )
}