import { useEffect, useState } from 'react';
import { request } from './api';
import { price, time } from './format';

export function OrderHistory() {
  const [result, setResult] = useState(null);
  const [failure, setFailure] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    request('/api/orders/', { signal: controller.signal }).then(
      (data) => setResult(data.orders),
      (error) => {
        if (!controller.signal.aborted) setFailure(error.message);
      },
    );
    return () => controller.abort();
  }, [attempt]);
  if (failure)
    return (
      <>
        <p role="alert">{failure}</p>
        <button
          className="secondary full"
          onClick={() => {
            setFailure('');
            setAttempt(attempt + 1);
          }}
        >
          Retry
        </button>
      </>
    );
  if (!result) return <p role="status">Loading orders…</p>;
  if (!result.length)
    return <p className="muted">Your demo orders will appear here.</p>;
  return result.map((order) => (
    <div className="order-line" key={order.id}>
      <div>
        <strong>{order.restaurant}</strong>
        <p>
          {order.items
            .map((item) => `${item.quantity} × ${item.name}`)
            .join(', ')}
        </p>
        <p>
          {order.fulfillment === 'pickup' ? 'Pickup' : 'Delivery'} ·{' '}
          {order.pickupLocation || order.area}
        </p>
        <p>
          {order.scheduledAt
            ? `Scheduled for ${time.format(new Date(order.scheduledAt))}`
            : time.format(new Date(order.createdAt))}
        </p>
        {order.payment.label && (
          <p>{order.payment.label} · Simulated payment</p>
        )}
      </div>
      <div>
        <strong>{price(order.total)}</strong>
        <p>Demo order</p>
      </div>
    </div>
  ));
}
