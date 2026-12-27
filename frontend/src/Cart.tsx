import { useEffect, useState } from 'react'
import { api } from './api'

type CartData = { items: { id: string; name: string; price: number; quantity: number }[]; total: number }

// version changes after each chat turn, which reloads the cart
export default function Cart({ version }: { version: number }) {
  const [cart, setCart] = useState<CartData | null>(null)

  useEffect(() => {
    api<CartData>('/cart').then(setCart).catch(() => setCart(null))
  }, [version])

  async function remove(id: string) {
    setCart(await api<CartData>(`/cart/${id}`, 'DELETE'))
  }

  if (!cart) return null
  return (
    <section className="rounded-lg border border-gray-300 p-3">
      <h2 className="font-semibold">Cart</h2>
      {cart.items.length === 0 && <p className="text-gray-500">Empty</p>}
      {cart.items.map((item) => (
        <p key={item.id} className="flex gap-2">
          <span>{item.quantity} × {item.name} (₹{item.price * item.quantity})</span>
          <button onClick={() => remove(item.id).catch(() => {})} className="ml-auto text-red-600">
            Remove
          </button>
        </p>
      ))}
      {cart.items.length > 0 && <p className="font-semibold">Total: ₹{cart.total}</p>}
    </section>
  )
}