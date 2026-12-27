import { useEffect, useState } from 'react'
import AuthForm from './AuthForm'
import Chat from './Chat'
import ProfileForm from './ProfileForm'
import { api, getToken, setToken } from './api'
import type { Profile } from './api'

export default function App() {
  const [loggedIn, setLoggedIn] = useState(getToken() !== null)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [tab, setTab] = useState<'chat' | 'profile'>('chat')

  useEffect(() => {
    if (!loggedIn) return
    api<Profile>('/profile')
      .then(setProfile)
      .catch(() => { setToken(null); setLoggedIn(false) }) // expired or bad token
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
          <nav className="flex gap-4">
            <button onClick={() => setTab('chat')} className={tab === 'chat' ? 'font-bold' : ''}>
              Chat
            </button>
            <button onClick={() => setTab('profile')} className={tab === 'profile' ? 'font-bold' : ''}>
              Profile
            </button>
            <button onClick={logout} className="ml-auto text-gray-600">Log out</button>
          </nav>
          {/* both stay loaded, so switching tabs keeps the chat */}
          <div className={tab === 'chat' ? '' : 'hidden'}><Chat /></div>
          <div className={tab === 'profile' ? '' : 'hidden'}>
            <ProfileForm profile={profile} onSaved={setProfile} />
          </div>
        </div>
      )}
    </main>
  )
}