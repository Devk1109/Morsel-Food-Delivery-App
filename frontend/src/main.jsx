import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { request } from './api';
import './style.css';

const money = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
});
const time = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata',
});
const price = value => money.format(value);
const image = name => `${import.meta.env.BASE_URL}img/${name}.jpg`;
const deliveryTime = (restaurant, area) => restaurant.time + [0, 3, 5, 7][area];
const storeKey = 'morsel-v1';

function readCart() {
  try {
    const data = JSON.parse(localStorage.getItem(storeKey));
    return { area: data?.area ?? 0, bag: data?.bag ?? null };
  } catch {
    return { area: 0, bag: null };
  }
}

function matchingRestaurants(restaurants, { area, cuisine, query, vegetarian, rating, sort }) {
  const terms = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const matches = restaurants.filter(restaurant => {
    const text = [restaurant.name, restaurant.tags, ...restaurant.menu.flatMap(item => [item.name, item.description])]
      .join(' ').toLowerCase();
    return restaurant.areas.includes(area) &&
      (cuisine === 'All' || cuisine === restaurant.cuisine) &&
      (!vegetarian || restaurant.veg) && (!rating || restaurant.rating >= 4.5) &&
      terms.every(term => text.includes(term));
  });
  if (sort === 'fast') matches.sort((a, b) => a.time - b.time);
  if (sort === 'rating') matches.sort((a, b) => b.rating - a.rating);
  return matches;
}

function Dialog({ title, children, close, busy }) {
  const ref = useRef();
  useEffect(() => {
    const modal = ref.current;
    const opener = document.activeElement;
    modal.showModal();
    return () => {
      modal.close();
      opener?.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog ref={ref} aria-labelledby="dialog-title" onCancel={event => { event.preventDefault(); close(); }}>
      <div className="dialog-head">
        <h2 id="dialog-title">{title}</h2>
        <button className="close" aria-label="Close" disabled={busy} onClick={close}>×</button>
      </div>
      <div className="dialog-content">{children}</div>
    </dialog>
  );
}

function Quantity({ name, count, change }) {
  return (
    <div className="qty">
      <button type="button" aria-label={`Remove one ${name}`} onClick={() => change(-1)}>−</button>
      <span>{count}</span>
      <button type="button" aria-label={`Add one ${name}`} disabled={count >= 20} onClick={() => change(1)}>+</button>
    </div>
  );
}

function Summary({ subtotal, fee }) {
  return (
    <div className="summary">
      <div><span>Subtotal</span><span>{price(subtotal)}</span></div>
      <div><span>Delivery</span><span>{fee ? price(fee) : "Free"}</span></div>
      <div><span>Total</span><span>{price(subtotal + fee)}</span></div>
    </div>
  );
}

function OrderHistory() {
  const [result, setResult] = useState(null);
  const [failure, setFailure] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    request('/api/orders/', { signal: controller.signal }).then(
      data => setResult(data.orders),
      error => { if (!controller.signal.aborted) setFailure(error.message); },
    );
    return () => controller.abort();
  }, [attempt]);
  if (failure) return <><p role="alert">{failure}</p><button className="secondary full" onClick={() => { setFailure(''); setAttempt(attempt + 1); }}>Retry</button></>;
  if (!result) return <p role="status">Loading orders…</p>;
  if (!result.length) return <p className="muted">Your demo orders will appear here.</p>;
  return result.map(order => (
    <div className="order-line" key={order.id}>
      <div><strong>{order.restaurant}</strong>
        <p>{order.items.map(item => `${item.quantity} × ${item.name}`).join(', ')}</p>
        <p>{order.fulfillment === 'pickup' ? 'Pickup' : 'Delivery'} · {order.pickupLocation || order.area}</p>
        <p>{order.scheduledAt ? `Scheduled for ${time.format(new Date(order.scheduledAt))}` : time.format(new Date(order.createdAt))}</p>
        {order.payment.label && <p>{order.payment.label} · Simulated payment</p>}
      </div>
      <div><strong>{price(order.total)}</strong><p>Demo order</p></div>
    </div>
  ));
}

function Checkout({ bag, area, areaName, totals, restaurant, csrfToken, busy, setBusy, onOrder }) {
  const canDeliver = restaurant.areas.includes(area);
  const [fulfillment, setFulfillment] = useState(canDeliver ? 'delivery' : 'pickup');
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
      restaurantId: bag.id, area, items: bag.items, fulfillment, timing, paymentMethod,
      scheduledAt: requestedTime?.toISOString() ?? null,
    };
    const key = JSON.stringify(orderDetails);
    if (requestId.current?.key !== key) requestId.current = { key, id: crypto.randomUUID() };
    submitting.current = true;
    setBusy(true);
    setFailure('');
    try {
      const order = await request('/api/orders/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({
          ...orderDetails, requestId: requestId.current.id, address,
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
          <label>Fulfillment
            <select value={fulfillment} onChange={event => setFulfillment(event.target.value)}>
              <option value="delivery" disabled={!canDeliver}>Delivery{!canDeliver ? ' unavailable' : ''}</option>
              <option value="pickup">Pickup</option>
            </select>
          </label>
          {fulfillment === 'delivery' ? <label>Delivery address
            <input required maxLength={180} placeholder="e.g. Flat 4B, 12 Park Road" value={address} onChange={event => setAddress(event.target.value)} />
          </label> : <p className="muted">Pickup at {restaurant.pickupAddress || restaurant.name}</p>}
          <label>When
            <select value={timing} onChange={event => setTiming(event.target.value)}>
              <option value="now">As soon as possible</option>
              <option value="scheduled">Schedule for later</option>
            </select>
          </label>
          {timing === 'scheduled' && <label>Scheduled time (your local time)
            <input type="datetime-local" required value={scheduledAt} onChange={event => setScheduledAt(event.target.value)} />
          </label>}
          <label>Demo payment
            <select value={paymentMethod} onChange={event => setPaymentMethod(event.target.value)}>
              <option value="upi">UPI</option>
              <option value="card">Credit card</option>
              <option value="net_banking">Net banking</option>
            </select>
          </label>
        </fieldset>
        <p className="muted">Use a sample address. Payment and fulfillment are simulated.</p>
        <Summary subtotal={totals.subtotal} fee={fulfillment === 'delivery' ? totals.fee : 0} />
        {failure && <p role="alert">{failure}</p>}
        <button className="primary" type="submit" disabled={busy}>{busy ? 'Placing order…' : 'Place demo order'}</button>
      </form>
    </>
  );
}

function App() {
  const [catalog, setCatalog] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [cart, setCart] = useState(readCart);
  const [filters, setFilters] = useState({ cuisine: 'All', query: '', vegetarian: false, rating: false, sort: 'popular' });
  const [view, setView] = useState(null);
  const [busy, setBusy] = useState(false);
  const results = useRef();
  useEffect(() => {
    const controller = new AbortController();
    request('/api/catalog/', { signal: controller.signal }).then(
      setCatalog,
      error => { if (!controller.signal.aborted) setLoadError(error.message); },
    );
    return () => controller.abort();
  }, [attempt]);
  useEffect(() => {
    try {
      localStorage.setItem(storeKey, JSON.stringify(cart));
    } catch {
      // The cart remains available for the current visit.
    }
  }, [cart]);

  if (loadError) return <main className="wrap restaurants"><p role="alert">{loadError}</p><button className="secondary" onClick={() => { setLoadError(''); setAttempt(attempt + 1); }}>Retry</button></main>;
  if (!catalog) return <main className="wrap restaurants"><p role="status">Loading Morsel…</p></main>;

  const { areas, cuisines, restaurants } = catalog;
  const area = areas[cart.area] ? cart.area : 0;
  const bag = cart.bag;
  const restaurantFor = id => restaurants.find(restaurant => restaurant.id === id);
  const bagRestaurant = restaurantFor(bag?.id);
  const bagItems = bagRestaurant ? Object.entries(bag.items).flatMap(([index, count]) => {
    const item = bagRestaurant.menu.find(entry => entry.id === index);
    return item && Number.isInteger(count) && count > 0 ? [{ index, count, name: item.name, cost: item.price }] : [];
  }) : [];
  const itemCount = bagItems.reduce((total, item) => total + item.count, 0);
  const totals = { subtotal: bagItems.reduce((total, item) => total + item.count * item.cost, 0), fee: bagRestaurant?.fee ?? 0 };
  const matches = matchingRestaurants(restaurants, { ...filters, area });
  const updateFilter = (key, value) => setFilters(previous => ({ ...previous, [key]: value }));
  const close = () => { if (!busy) setView(null); };

  function changeQuantity(id, index, change, replace = false) {
    if (bag && bag.id !== id && !replace) {
      setView({ type: 'replace', id, index });
      return;
    }
    setCart(previous => {
      const items = previous.bag?.id === id ? { ...previous.bag.items } : {};
      const count = Math.min(20, (items[index] ?? 0) + change);
      if (count > 0) items[index] = count;
      else delete items[index];
      return { ...previous, bag: Object.keys(items).length ? { id, items } : null };
    });
    if (replace) setView({ type: 'menu', id });
  }

  let title;
  let body;
  if (view?.type === 'area') {
    title = 'Delivery area';
    body = areas.map((name, index) => <div className="area-line" key={name}><strong>{name}</strong>
      <button className="secondary" disabled={index === area} aria-label={`Select ${name}`} onClick={() => {
        setCart(previous => ({ ...previous, area: index }));
        close();
      }}>{index === area ? 'Current area' : 'Select'}</button></div>);
  }
  if (view?.type === 'menu') {
    const restaurant = restaurantFor(view.id);
    title = restaurant.name;
    body = <>
      <p className="muted">{restaurant.tags} · ★ {restaurant.rating.toFixed(1)} · {deliveryTime(restaurant, area)} min</p>
      {restaurant.menu.map(({ id: index, name, description, price: cost, available = true }) => {
        const count = bag?.id === view.id ? bag.items[index] : 0;
        const change = amount => changeQuantity(view.id, index, amount);
        return <div className="menu-item" key={index}>
          <div><h3>{name}</h3><p>{description}</p><p>{price(cost)}</p></div>
          {!available ? <span className="muted">Unavailable</span> : count ? <Quantity name={name} count={count} change={change} /> :
            <button className="secondary" aria-label={`Add ${name}`} onClick={() => change(1)}>Add</button>}
        </div>;
      })}
      <button className="primary full" onClick={() => setView({ type: 'bag' })}>View bag</button>
    </>;
  }
  if (view?.type === 'replace') {
    title = 'Start a new bag?';
    body = <>
      <p className="muted">Your bag contains items from {bagRestaurant?.name}. Replace them to order from {restaurantFor(view.id).name}.</p>
      <button className="primary full" onClick={() => changeQuantity(view.id, view.index, 1, true)}>Replace bag</button>
      <button className="secondary full" onClick={() => setView({ type: 'menu', id: view.id })}>Keep current bag</button>
    </>;
  }
  if (view?.type === 'bag') {
    title = 'Your bag';
    body = bagItems.length ? <>
      <p className="muted">{bagRestaurant.name}</p>
      {bagItems.map(({ index, count, name, cost }) => <div className="bag-line" key={index}>
        <div><strong>{name}</strong><p>{price(cost * count)}</p></div>
        <Quantity name={name} count={count} change={amount => changeQuantity(bag.id, index, amount)} />
      </div>)}
      <Summary {...totals} />
      <button className="primary full" onClick={() => setView({ type: 'checkout' })}>Continue to checkout</button>
    </> : <p className="muted">Your bag is empty.</p>;
  }
  if (view?.type === 'checkout') {
    const available = bagItems.length > 0;
    title = available ? 'Checkout' : 'Your bag';
    body = available ? <Checkout restaurant={bagRestaurant} bag={bag} area={area} areaName={areas[area]} totals={totals} busy={busy} setBusy={setBusy} csrfToken={catalog.csrfToken} onOrder={order => {
      setCart(previous => ({ ...previous, bag: null }));
      setView({ type: 'confirmation', order });
    }} /> : <>
      <p className="muted">Your bag is empty.</p>
    </>;
  }
  if (view?.type === 'confirmation') {
    title = 'Demo order placed';
    body = <><p className="muted" role="status">{view.order.confirmation}</p>
      <p className="muted">{view.order.restaurant} · {price(view.order.total)}</p>
      {view.order.scheduledAt && <p className="muted">{time.format(new Date(view.order.scheduledAt))} IST</p>}
      {view.order.pickupLocation && <p className="muted">{view.order.pickupLocation}</p>}
      <button className="primary full" onClick={() => setView({ type: 'orders' })}>View orders</button></>;
  }
  if (view?.type === 'orders') {
    title = 'Your orders';
    body = <OrderHistory />;
  }

  return (
    <>
      <header className="top">
        <div className="wrap top-inner">
          <a className="wordmark" href="#home" aria-label="Morsel home"><span className="brand-mark" aria-hidden="true">✳</span>morsel<span className="brand-period">.</span></a>
          <button className="location" onClick={() => setView({ type: 'area' })}><span className="pin" aria-hidden="true">⌖</span><span><small>Deliver to</small><strong>{areas[area]}, Bengaluru</strong></span><span className="chevron" aria-hidden="true">⌄</span></button>
          <nav aria-label="Main navigation">
            <button className="quiet" onClick={() => setView({ type: 'orders' })}>Orders</button>
            <button className="cart-button" onClick={() => setView({ type: 'bag' })}>Bag <span>{itemCount}</span></button>
          </nav>
        </div>
      </header>
      <main className="wrap" id="home">
        <section className="hero" aria-labelledby="headline">
          <img className="hero-image" src={image('hero')} alt="" fetchPriority="high" />
          <div className="hero-copy">
            <div className="eyebrow"><span aria-hidden="true">✳</span> BENGALURU FOOD DELIVERY</div>
            <h1 id="headline">What are you<br /> <em>craving?</em></h1>
            <form className="search" role="search" onSubmit={event => { event.preventDefault(); results.current.scrollIntoView(); }}>
              <label className="sr-only" htmlFor="search-input">Search restaurants or dishes</label><span aria-hidden="true">⌕</span>
              <input id="search-input" type="search" placeholder="Search restaurants or dishes" value={filters.query} onChange={event => updateFilter('query', event.target.value)} />
              <button type="submit">Search</button>
            </form>
          </div>
        </section>
        <section className="cuisines" aria-labelledby="cuisine-title">
          <h2 id="cuisine-title">Explore by cuisine</h2>
          <div className="cuisine-list">
            {cuisines.map(([label, photo]) => <button className="cuisine" key={label} aria-pressed={filters.cuisine === label} onClick={() => updateFilter('cuisine', label)}>
              <span className="picture" aria-hidden="true">{photo ? <img src={image(photo)} alt="" /> : '✳'}</span><span>{label}</span>
            </button>)}
          </div>
        </section>
        <section className="restaurants" ref={results} aria-labelledby="restaurants-title">
          <div className="listing-head">
            <div>
              <h2 id="restaurants-title">{filters.query.trim() ? 'Search results' : filters.cuisine === 'All' ? 'Popular near you' : filters.cuisine}</h2>
              <p role="status">{matches.length} {matches.length === 1 ? 'restaurant' : 'restaurants'} in {areas[area]}</p>
            </div>
            <div className="filters" aria-label="Restaurant filters">
              <button className="pill" aria-pressed={filters.rating} onClick={() => updateFilter('rating', !filters.rating)}>★ 4.5+</button>
              <button className="pill" aria-pressed={filters.vegetarian} onClick={() => updateFilter('vegetarian', !filters.vegetarian)}>Pure veg</button>
              <label className="sort"><span className="sr-only">Sort restaurants</span>
                <select value={filters.sort} onChange={event => updateFilter('sort', event.target.value)}>
                  <option value="popular">Recommended</option><option value="fast">Fastest delivery</option><option value="rating">Top rated</option>
                </select>
              </label>
            </div>
          </div>
          <div className="cards">
            {matches.map(restaurant => <button type="button" className="card" key={restaurant.id} onClick={() => setView({ type: 'menu', id: restaurant.id })}>
              <img className="card-photo" src={image(restaurant.image)} alt="" loading="lazy" />
              <div className="card-info">
                <div className="card-title"><h3>{restaurant.name}</h3><span className="rating" aria-label={`Rated ${restaurant.rating} out of 5`}>★ {restaurant.rating.toFixed(1)}</span></div>
                <p>{restaurant.tags}</p><div className="card-details">{deliveryTime(restaurant, area)} min <span>·</span> {price(restaurant.price)} for one</div>
              </div>
            </button>)}
            {!matches.length && <div className="listing-empty"><h3>No restaurants found</h3><p>Try a different search or clear your filters.</p>
              <button className="secondary" onClick={() => setFilters({ cuisine: 'All', query: '', vegetarian: false, rating: false, sort: 'popular' })}>Clear filters</button>
            </div>}
          </div>
        </section>
      </main>
      <footer className="footer"><div className="wrap"><span className="wordmark">morsel<span className="brand-period">.</span></span><span>Bengaluru food delivery demo</span></div></footer>
      {view && <Dialog title={title} close={close} busy={busy}>{body}</Dialog>}
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
