import React, { useEffect, useState } from 'react';
import { FolderPlus, Layers, Plus, Trash2, TrendingUp } from 'lucide-react';
import CompanyAutocompleteInput from '../ui/CompanyAutocompleteInput';
import AlertBanner from '../ui/AlertBanner';
import Spinner from '../ui/Spinner';

async function wlRequest(path, options = {}) {
  const res = await fetch(path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  let body = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    throw new Error(body?.detail || body?.message || `Request failed (${res.status})`);
  }
  return body;
}

/**
 * CustomWatchlistsPanel (Module 9)
 * Multi-watchlist management backed by PostgreSQL (/api/watchlist/lists).
 * Preserves existing flat SavedStock watchlist completely intact.
 */
export default function CustomWatchlistsPanel({ onSelectStock }) {
  const [lists, setLists] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [newListName, setNewListName] = useState('');
  const [newTicker, setNewTicker] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await wlRequest('/api/watchlist/lists');
        if (!active) return;
        const rows = Array.isArray(res?.data) ? res.data : [];
        setLists(rows);
        setSelectedId((prev) => {
          if (prev && rows.some((r) => r.watchlist_id === prev)) return prev;
          return rows.length > 0 ? rows[0].watchlist_id : null;
        });
      } catch (err) {
        if (active) setError(err?.message || 'Unable to load custom watchlists.');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const activeList = lists.find((l) => l.watchlist_id === selectedId) || null;

  const handleCreateList = async (e) => {
    e.preventDefault();
    const clean = newListName.trim();
    if (!clean) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await wlRequest('/api/watchlist/lists', {
        method: 'POST',
        body: JSON.stringify({ name: clean }),
      });
      setNewListName('');
      setLists((prev) => [created, ...prev]);
      setSelectedId(created.watchlist_id);
      setSuccess(`Created watchlist "${created.name}".`);
    } catch (err) {
      setError(err?.message || 'Failed to create watchlist.');
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteList = async (watchlistId, name) => {
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await wlRequest(`/api/watchlist/lists/${watchlistId}`, { method: 'DELETE' });
      setLists((prev) => {
        const next = prev.filter((l) => l.watchlist_id !== watchlistId);
        if (selectedId === watchlistId) {
          setSelectedId(next.length > 0 ? next[0].watchlist_id : null);
        }
        return next;
      });
      setSuccess(`Deleted watchlist "${name}".`);
    } catch (err) {
      setError(err?.message || 'Failed to delete watchlist.');
    } finally {
      setBusy(false);
    }
  };

  const handleAddTicker = async (e) => {
    e.preventDefault();
    const clean = newTicker.trim().toUpperCase();
    if (!clean || !activeList) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      const item = await wlRequest(`/api/watchlist/lists/${activeList.watchlist_id}/stocks`, {
        method: 'POST',
        body: JSON.stringify({ ticker: clean }),
      });
      setNewTicker('');
      setLists((prev) =>
        prev.map((l) =>
          l.watchlist_id === activeList.watchlist_id
            ? { ...l, items: [item, ...(l.items || [])] }
            : l
        )
      );
      setSuccess(`Added ${item.ticker} to "${activeList.name}".`);
    } catch (err) {
      setError(err?.message || 'Failed to add stock to watchlist.');
    } finally {
      setBusy(false);
    }
  };

  const handleRemoveItem = async (watchlistId, itemId, ticker) => {
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await wlRequest(`/api/watchlist/lists/${watchlistId}/stocks/${itemId}`, {
        method: 'DELETE',
      });
      setLists((prev) =>
        prev.map((l) =>
          l.watchlist_id === watchlistId
            ? { ...l, items: (l.items || []).filter((i) => i.item_id !== itemId) }
            : l
        )
      );
      setSuccess(`Removed ${ticker} from watchlist.`);
    } catch (err) {
      setError(err?.message || 'Failed to remove stock.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="neu-card p-5 space-y-4" data-testid="custom-watchlists-panel">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-200/80">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-50 border border-blue-200 text-blue-600">
            <Layers className="h-4 w-4" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-slate-900">Custom Watchlists</h4>
            <p className="text-xs text-slate-600">Organize saved stocks into named lists persisted in PostgreSQL</p>
          </div>
        </div>

        <form onSubmit={handleCreateList} className="flex items-center gap-2">
          <input
            type="text"
            value={newListName}
            onChange={(e) => setNewListName(e.target.value)}
            placeholder="New watchlist name…"
            maxLength={80}
            aria-label="New watchlist name"
            data-testid="new-watchlist-name-input"
            className="px-3 py-1.5 rounded-xl bg-white border border-slate-200 text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
          />
          <button
            type="submit"
            disabled={busy || !newListName.trim()}
            data-testid="create-watchlist-btn"
            className="btn-primary py-1.5 px-3 text-xs inline-flex items-center gap-1"
          >
            <FolderPlus className="h-3.5 w-3.5" />
            <span>Create</span>
          </button>
        </form>
      </div>

      {error && <AlertBanner message={error} variant="error" onClose={() => setError(null)} />}
      {success && <AlertBanner message={success} variant="success" onClose={() => setSuccess(null)} />}

      {loading ? (
        <div className="flex items-center justify-center py-6 gap-2 text-xs text-slate-600">
          <Spinner className="h-4 w-4 text-blue-600" />
          Loading custom watchlists…
        </div>
      ) : lists.length === 0 ? (
        <div className="neu-inset rounded-xl p-5 text-center text-xs text-slate-600">
          No custom watchlists yet. Create one above (for example, <strong>Core India</strong> or <strong>US Tech</strong>).
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            {lists.map((list) => {
              const active = list.watchlist_id === activeList?.watchlist_id;
              return (
                <button
                  key={list.watchlist_id}
                  type="button"
                  onClick={() => setSelectedId(list.watchlist_id)}
                  data-testid={`watchlist-tab-${list.watchlist_id}`}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all border ${
                    active
                      ? 'bg-blue-600 text-white border-blue-600 shadow-sm'
                      : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {list.name} ({list.items?.length || 0})
                </button>
              );
            })}
          </div>

          {activeList && (
            <div className="neu-inset rounded-xl p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-900">{activeList.name}</span>
                <button
                  type="button"
                  onClick={() => handleDeleteList(activeList.watchlist_id, activeList.name)}
                  disabled={busy}
                  data-testid={`delete-watchlist-btn-${activeList.watchlist_id}`}
                  className="text-xs font-medium text-rose-600 hover:text-rose-800 inline-flex items-center gap-1"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete List
                </button>
              </div>

              <form onSubmit={handleAddTicker} className="flex flex-wrap items-center gap-2">
                <div className="flex-1 min-w-[200px]">
                  <CompanyAutocompleteInput
                    value={newTicker}
                    onChange={setNewTicker}
                    onSelect={(item) => setNewTicker(item.ticker)}
                    placeholder="Add stock symbol (e.g., INFY.NS, AAPL)…"
                  />
                </div>
                <button
                  type="submit"
                  disabled={busy || !newTicker.trim()}
                  data-testid="add-to-named-watchlist-btn"
                  className="btn-secondary py-1.5 px-3 text-xs font-semibold text-blue-700 inline-flex items-center gap-1"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Stock
                </button>
              </form>

              {(activeList.items || []).length === 0 ? (
                <p className="text-xs text-slate-500 py-2">No stocks in this watchlist yet.</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                  {activeList.items.map((item) => (
                    <div
                      key={item.item_id}
                      className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-white border border-slate-200"
                    >
                      <div className="min-w-0">
                        <span className="font-mono text-xs font-bold text-slate-900 block truncate">
                          {item.ticker}
                        </span>
                        <span className="text-[11px] text-slate-500 block truncate">
                          {item.company_name || item.exchange || ''}
                        </span>
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        {typeof onSelectStock === 'function' && (
                          <button
                            type="button"
                            onClick={() => onSelectStock(item.ticker)}
                            className="p-1.5 rounded-lg text-blue-600 hover:bg-blue-50"
                            title={`Analyze ${item.ticker}`}
                          >
                            <TrendingUp className="h-3.5 w-3.5" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleRemoveItem(activeList.watchlist_id, item.item_id, item.ticker)}
                          disabled={busy}
                          className="p-1.5 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50"
                          title={`Remove ${item.ticker}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
