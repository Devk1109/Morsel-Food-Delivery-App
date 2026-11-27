export async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(
      data?.error ?? 'Morsel is temporarily unavailable. Try again.',
    );
  }
  return data;
}
