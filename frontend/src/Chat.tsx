import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { streamChat } from './api'
import type { ChatEvent } from './api'
import { INPUT } from './options'
import Cart from './Cart'
import OrderStatus from './OrderStatus'

type Turn = { user: string; reply: string; trace: string[]; preview?: ChatEvent; askYes: boolean }

function apply(turn: Turn, e: ChatEvent): Turn {
  if (e.type === 'token') return { ...turn, reply: turn.reply + e.text }
  if (e.type === 'reply' || e.type === 'error') return { ...turn, reply: e.text ?? '' }
  if (e.type === 'tool')
    return { ...turn, trace: [...turn.trace, `${e.name} ${JSON.stringify(e.args)}`] }
  if (e.type === 'blocked')
    return { ...turn, trace: [...turn.trace, `blocked: ${e.reason}`],
             askYes: turn.askYes || !!e.reason?.startsWith('This is a large order') }
  if (e.type === 'preview') return { ...turn, preview: e, askYes: true }
  return turn
}

export default function Chat() {
  const [chatId, setChatId] = useState(() => crypto.randomUUID())
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [version, setVersion] = useState(0)
  const [orderId, setOrderId] = useState(() => Number(localStorage.getItem('orderId')))

  async function send(message: string) {
    setBusy(true)
    setText('')
    setTurns((list) => [...list, { user: message, reply: '', trace: [], askYes: false }])
    // change only the newest turn
    const update = (event: ChatEvent) => {
      if (event.type === 'order' && event.order_id) {
        setOrderId(event.order_id)
        localStorage.setItem('orderId', String(event.order_id))
      }
      setTurns((list) => [...list.slice(0, -1), apply(list[list.length - 1], event)])
    }
    try {
      await streamChat(message, chatId, update)
    } catch (e) {
      update({ type: 'error', text: (e as Error).message })
    } finally {
      setBusy(false)
      setVersion((v) => v + 1) // the chat may have changed the cart
    }
  }

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    if (text.trim() && !busy) send(text.trim())
  }

  return (
    <div className="space-y-4">
      <button disabled={busy} className="text-orange-700 underline disabled:opacity-50"
              onClick={() => { setChatId(crypto.randomUUID()); setTurns([]) }}>
        New chat
      </button>
      {orderId > 0 && <OrderStatus key={orderId} orderId={orderId} />}
      <Cart version={version} />

      {turns.map((turn, i) => (
        <div key={i} className="space-y-2">
          <p className="ml-auto w-fit rounded-lg bg-orange-100 px-3 py-2">{turn.user}</p>
          {turn.trace.length > 0 && (
            <ul className="space-y-1 text-xs break-all text-gray-500">
              {turn.trace.map((line, j) => <li key={j}>⚙ {line}</li>)}
            </ul>
          )}
          {turn.preview && (
            <div className="rounded-lg border border-gray-300 p-3">
              <p className="font-semibold">Order preview</p>
              {turn.preview.items?.map((item) => (
                <p key={item.id}>{item.quantity} × {item.name} @ ₹{item.price}</p>
              ))}
              <p className="font-semibold">Total: ₹{turn.preview.total}</p>
              {turn.preview.over_budget && <p className="text-red-600">Above your budget</p>}
            </div>
          )}
          <p className="whitespace-pre-wrap">{turn.reply || (busy && i === turns.length - 1 ? '...' : '')}</p>
          {turn.askYes && !busy && i === turns.length - 1 && (
            <button onClick={() => send('yes')} className="rounded bg-green-700 px-4 py-2 text-white">
              Yes, place the order
            </button>
          )}
        </div>
      ))}

      <form onSubmit={submit} className="flex gap-2">
        <input className={INPUT} value={text} maxLength={500} placeholder="What would you like?"
               onChange={(e) => setText(e.target.value)} />
        <button disabled={busy} className="rounded bg-orange-600 px-4 text-white disabled:opacity-50">
          Send
        </button>
      </form>
    </div>
  )
}