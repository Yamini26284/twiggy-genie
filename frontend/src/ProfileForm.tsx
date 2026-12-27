import { useEffect, useState } from 'react'
import type { SyntheticEvent } from 'react'
import { api } from './api'
import type { Profile } from './api'
import { ALLERGENS, DIETS, INPUT } from './options'

type Props = { profile: Profile; onSaved: (profile: Profile) => void }

export default function ProfileForm({ profile, onSaved }: Props) {
  const [form, setForm] = useState(profile) // a copy the user edits
  const [cities, setCities] = useState<string[]>([])
  const [message, setMessage] = useState('')

  useEffect(() => {
    api<string[]>('/cities').then(setCities).catch(() => setMessage('Could not load cities'))
  }, [])

  function change(changes: Partial<Profile>) {
    setForm({ ...form, ...changes })
    setMessage('')
  }

  function toggle(name: string) {
    const list = form.allergens
    change({ allergens: list.includes(name) ? list.filter((a) => a !== name) : [...list, name] })
  }

  async function save(event: SyntheticEvent) {
    event.preventDefault()
    try {
      const saved = await api<Profile>('/profile', 'PUT', { ...form, address: form.address ?? '' })
      onSaved(saved)
      setMessage('Saved')
    } catch (e) {
      setMessage((e as Error).message)
    }
  }

  return (
    <form onSubmit={save} className="space-y-3">
      <h2 className="text-xl font-semibold">Your profile</h2>
      <label className="block">Name
        <input required className={INPUT} value={form.name}
               onChange={(e) => change({ name: e.target.value })} />
      </label>
      <label className="block">City
        <select className={INPUT} value={form.city} onChange={(e) => change({ city: e.target.value })}>
          {cities.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="block">Diet
        <select className={INPUT} value={form.diet} onChange={(e) => change({ diet: e.target.value })}>
          {DIETS.map((d) => <option key={d}>{d}</option>)}
        </select>
      </label>
      <fieldset className="flex flex-wrap gap-3">
        <legend className="mb-1">Allergies</legend>
        {ALLERGENS.map((a) => (
          <label key={a} className="flex items-center gap-1">
            <input type="checkbox" checked={form.allergens.includes(a)} onChange={() => toggle(a)} />
            {a.replace('_', ' ')}
          </label>
        ))}
      </fieldset>
      <label className="block">Budget per dish (₹)
        <input type="number" min="1" required className={INPUT} value={form.budget || ''}
               onChange={(e) => change({ budget: Number(e.target.value) })} />
      </label>
      <label className="block">Address
        <input className={INPUT} value={form.address ?? ''}
               onChange={(e) => change({ address: e.target.value })} />
      </label>
      <button className="w-full rounded bg-orange-600 p-2 text-white">Save</button>
      {message && <p className={message === 'Saved' ? 'text-green-700' : 'text-red-600'}>{message}</p>}
    </form>
  )
}