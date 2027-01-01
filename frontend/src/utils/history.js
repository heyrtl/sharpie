const STORAGE_KEY = 'sharpie:history:v1';
const MAX_ITEMS = 30;

function read() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (err) {
    console.error('Failed to read history:', err);
    return [];
  }
}

function write(items) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  } catch (err) {
    console.error('Failed to persist history:', err);
  }
}

export function loadHistory() {
  return read();
}

export function addHistoryEntry(entry) {
  const next = [
    {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      created_at: new Date().toISOString(),
      ...entry,
    },
    ...read(),
  ].slice(0, MAX_ITEMS);

  write(next);
  return next;
}

export function removeHistoryEntry(id) {
  const next = read().filter((item) => item.id !== id);
  write(next);
  return next;
}

export function clearHistory() {
  write([]);
  return [];
}
