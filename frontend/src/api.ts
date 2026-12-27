export type Profile = {
  name: string
  email: string | null
  city: string
  diet: string
  allergens: string[]
  budget: number
  address: string | null
  lat: number | null
  lng: number | null
}

export function getToken() {
  return localStorage.getItem('token')
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem('token', token)
  else {
    localStorage.removeItem('token')
    localStorage.removeItem('orderId') // don't show one user's order to the next
  }
}

// One place for every call to the backend
export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const res = await fetch('/backend' + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = data.detail
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(', ')
      : (detail ?? 'Something went wrong')
    throw new Error(message)
  }
  return data as T
}

export type ChatEvent = {
  type: 'token' | 'tool' | 'blocked' | 'preview' | 'order' | 'reply' | 'stats' | 'error'
  text?: string
  name?: string
  args?: Record<string, unknown>
  reason?: string
  items?: { id: string; name: string; price: number; quantity: number }[]
  total?: number
  over_budget?: boolean
  order_id?: number
}

// Sends one message and calls onEvent for each event as it arrives
export async function streamChat(message: string, chatId: string,
                                 onEvent: (event: ChatEvent) => void) {
  const res = await fetch('/backend/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${getToken()}` },
    body: JSON.stringify({ message, chat_id: chatId }),
  })
  if (!res.ok || !res.body) throw new Error(`Chat failed (${res.status}). Try logging in again.`)

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    const parts = buffer.split('\n\n') // a blank line ends each event
    buffer = parts.pop()!             // the last part may be incomplete
    for (const part of parts) {
      if (part.startsWith('data: ')) onEvent(JSON.parse(part.slice(6)))
    }
  }
}