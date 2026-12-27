import { useEffect, useState } from 'react'
import { api } from './api'

type Order = { order_id: number; status: string; total: number; eta_minutes: number | null }

export default function OrderStatus({ orderId }: { orderId: number }) {
  const [order, setOrder] = useState<Order | null>(null)
  const [error, setError] = useState('')
  const finished = order?.status === 'DELIVERED' || order?.status === 'CANCELLED'

  useEffect(() => {
    const load = () => api<Order>(`/orders/${orderId}`).then(setOrder).catch(() => {})
    load()
    if (finished) return
    const timer = setInterval(load, 5000) // ask again every 5 seconds
    return () => clearInterval(timer)
  }, [orderId, finished])

  async function cancel() {
    try {
      setOrder(await api<Order>(`/orders/${orderId}/cancel`, 'POST'))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  if (!order) return null
  return (
    <section className="rounded-lg border border-green-700 p-3">
      <h2 className="font-semibold">Order #{order.order_id}: {order.status.replaceAll('_', ' ')}</h2>
      <p>₹{order.total}, usual time {order.eta_minutes} minutes</p>
      {(order.status === 'PLACED' || order.status === 'ACCEPTED') && (
        <button onClick={cancel} className="text-red-600 underline">Cancel order</button>
      )}
      {error && <p className="text-red-600">{error}</p>}
    </section>
  )
}