import { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import { Bot, Check, X, RefreshCw, ArrowRight } from "lucide-react";
import api from "../lib/api";

// MCP agent reclassification suggestions — proposed by an external agent,
// approved/rejected here by the admin.
export default function ReclassSuggestions() {
  const [data, setData] = useState({ suggestions: [], counts: {} });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    api.get("/api/admin/reclass-suggestions?status=pending")
      .then((r) => setData(r.data))
      .catch(() => { /* silent */ })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (id, action) => {
    setBusy(id);
    try {
      await api.post(`/api/admin/reclass-suggestions/${id}/${action}`);
      toast.success(action === "approve" ? "Applied — division updated" : "Suggestion rejected");
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Action failed");
    } finally { setBusy(""); }
  };

  const items = data.suggestions || [];
  // Hide the whole panel when there is nothing pending (keeps the queue clean)
  if (!loading && items.length === 0) return null;

  return (
    <div className="mx-8 mt-5 bg-white border border-violet-200 rounded-sm" data-testid="reclass-suggestions-panel">
      <div className="px-4 py-3 border-b border-violet-100 flex items-center justify-between gap-2 flex-wrap">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Bot size={15} className="text-violet-600" /> AI agent reclassification suggestions
          <span className="text-[10px] font-bold uppercase bg-violet-50 text-violet-700 px-1.5 py-0.5 rounded">{items.length} pending</span>
        </h3>
        <button onClick={load} className="inline-flex items-center gap-1 px-2 py-1 text-xs border border-slate-200 rounded hover:border-slate-300" data-testid="reclass-refresh">
          <RefreshCw size={12} /> Refresh
        </button>
      </div>
      {loading ? (
        <div className="p-6 text-center text-sm text-slate-400">Loading…</div>
      ) : (
        <div className="divide-y divide-slate-100">
          {items.map((s) => (
            <div key={s.id} className="px-4 py-3 flex items-start justify-between gap-4" data-testid={`reclass-row-${s.id}`}>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold text-slate-900 truncate">{s.product_name}</div>
                <div className="flex items-center gap-2 mt-1 flex-wrap text-xs">
                  <span className="px-1.5 py-0.5 bg-slate-100 text-slate-600 rounded">{s.current_division || "(none)"}</span>
                  <ArrowRight size={12} className="text-slate-400" />
                  <span className="px-1.5 py-0.5 bg-emerald-50 text-emerald-700 font-semibold rounded">{s.suggested_division}</span>
                  {s.sku_code && <span className="text-slate-400 font-mono">{s.sku_code}</span>}
                </div>
                {s.reason && <p className="text-xs text-slate-500 mt-1 italic">"{s.reason}"</p>}
              </div>
              <div className="shrink-0 flex gap-2">
                <button
                  onClick={() => act(s.id, "approve")}
                  disabled={busy === s.id}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs bg-emerald-600 text-white rounded-sm font-semibold hover:bg-emerald-700 disabled:opacity-60"
                  data-testid={`reclass-approve-${s.id}`}
                >
                  <Check size={12} /> Apply
                </button>
                <button
                  onClick={() => act(s.id, "reject")}
                  disabled={busy === s.id}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs border border-slate-200 text-slate-600 rounded-sm hover:border-red-300 hover:text-red-600 disabled:opacity-60"
                  data-testid={`reclass-reject-${s.id}`}
                >
                  <X size={12} /> Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
