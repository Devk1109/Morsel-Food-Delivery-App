import { useRef, useState } from 'react';
import { request } from './api';
import { price } from './format';

export function Summary({ subtotal, fee }) {
  return (
    <div className="summary">
      <div>
        <span>Subtotal</span>
        <span>{price(subtotal)}</span>
      </div>
      <div>
        <span>Delivery</span>
        <span>{fee ? price(fee) : 'Free'}</span>
      </div>
      <div>
        <span>Total</span>
        <span>{price(subtotal + fee)}</span>
      </div>
    </div>
  );
}

export function Checkout({
  bag,
  area,
  areaName,
  totals,
  restaurant,
  csrfToken,
  busy,
  setBusy,
  onOrder,
}) {
  const canDeliver = restaurant.areas.includes(area);
  const [fulfillment, setFulfillment] = useState(
    canDeliver ? 'delivery' : 'pickup',
  );
  const [timing, setTiming] = useState('now');
  const [scheduledAt, setScheduledAt] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('upi');
  const [address, setAddress] = useState('');
  const [failure, setFailure] = useState('');
  const requestId = useRef(null);
  const submitting = useRef(false);
  async function submit(event) {
    event.preventDefault();
    if (submitting.current) return;
    if (fulfillment === 'delivery' && !address.trim()) {
      setFailure('Enter a sample delivery address.');
      return;
    }
    const requestedTime = timing === 'scheduled' ? new Date(scheduledAt) : null;
    if (requestedTime && Number.isNaN(requestedTime.getTime())) {
      setFailure('Choose a scheduled date and time.');
      return;
    }
    const orderDetails = {
      restaurantId: bag.id,
      area,
      items: bag.items,
      fulfillment,
      timing,
      paymentMethod,
      scheduledAt: requestedTime?.toISOString() ?? null,
    };
    const key = JSON.stringify(orderDetails);
    if (requestId.current?.key !== key)
      requestId.current = { key, id: crypto.randomUUID() };
    submitting.current = true;
    setBusy(true);
    setFailure('');
    try {
      const order = await request('/api/orders/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken,
        },
        body: JSON.stringify({
          ...orderDetails,
          requestId: requestId.current.id,
          address,
        }),
      });
      onOrder(order);
    } catch (error) {
      setFailure(error.message);
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }
  return (
    <>
      <p className="muted">Demo order · {areaName}, Bengaluru</p>
      <form className="checkout" onSubmit={submit}>
        <fieldset className="checkout-fields" disabled={busy}>
          <label>
            Fulfillment
            <select
              value={fulfillment}
              onChange={(event) => setFulfillment(event.target.value)}
            >
              <option value="delivery" disabled={!canDeliver}>
                Delivery{!canDeliver ? ' unavailable' : ''}
              </option>
              <option value="pickup">Pickup</option>
            </select>
          </label>
          {fulfillment === 'delivery' ? (
            <label>
              Delivery address
              <input
                required
                maxLength={180}
                placeholder="e.g. Flat 4B, 12 Park Road"
                value={address}
                onChange={(event) => setAddress(event.target.value)}
              />
            </label>
          ) : (
            <p className="muted">
              Pickup at {restaurant.pickupAddress || restaurant.name}
            </p>
          )}
          <label>
            When
            <select
              value={timing}
              onChange={(event) => setTiming(event.target.value)}
            >
              <option value="now">As soon as possible</option>
              <option value="scheduled">Schedule for later</option>
            </select>
          </label>
          {timing === 'scheduled' && (
            <label>
              Scheduled time (your local time)
              <input
                type="datetime-local"
                required
                value={scheduledAt}
                onChange={(event) => setScheduledAt(event.target.value)}
              />
            </label>
          )}
          <label>
            Demo payment
            <select
              value={paymentMethod}
              onChange={(event) => setPaymentMethod(event.target.value)}
            >
              <option value="upi">UPI</option>
              <option value="card">Credit card</option>
              <option value="net_banking">Net banking</option>
            </select>
          </label>
        </fieldset>
        <p className="muted">
          Use a sample address. Payment and fulfillment are simulated.
        </p>
        <Summary
          subtotal={totals.subtotal}
          fee={fulfillment === 'delivery' ? totals.fee : 0}
        />
        {failure && <p role="alert">{failure}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? 'Placing order…' : 'Place demo order'}
        </button>
      </form>
    </>
  );
}
