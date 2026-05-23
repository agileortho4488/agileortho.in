import { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import {
  TrendingUp, Target, Zap, Award, FileText, RefreshCw, Copy,
  ExternalLink, AlertCircle, CheckCircle2, BarChart3, Clipboard, Loader2,
} from "lucide-react";
import api from "../lib/api";

const SITE_URL = "sc-domain:agileortho.in";

export default function AdminSeoInsights() {
  const [days, setDays] = useState(28);
  const [status, setStatus] = useState(null);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState("near_page_one");
  const [suggestion, setSuggestion] = useState(null);
  const [suggestLoading, setSuggestLoading] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([
      api.get("/api/admin/gsc/status"),
      api.get(`/api/admin/seo/insights?site_url=${encodeURIComponent(SITE_URL)}&days=${days}`),
    ])
      .then(([s, d]) => {
        setStatus(s.data);
        setData(d.data);
      })
      .catch((e) => toast.error(e?.response?.data?.detail || "Failed to load SEO insights"))
      .finally(() => setLoading(false));
  }, [days]);

  useEffect(() => { load(); }, [load]);

  const connectGsc = async () => {
    try {
      const r = await api.get("/api/admin/gsc/connect");
      window.location.href = r.data.auth_url;
    } catch (e) {
      toast.error("Connect failed — check GOOGLE_OAUTH_CLIENT_ID in backend .env");
    }
  };

  const suggestPage = async (query) => {
    setSuggestLoading(true);
    setSuggestion(null);
    try {
      const r = await api.post("/api/admin/seo/buy-page-suggestion", { query });
      setSuggestion(r.data);
    } catch {
      toast.error("Suggestion failed");
    } finally {
      setSuggestLoading(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast.success("Copied to clipboard");
  };

  if (!status?.connected) {
    return (
      <div className="p-8" data-testid="seo-insights-page">
        <h1 className="text-2xl font-semibold text-slate-900">SEO Insights</h1>
        <div className="mt-6 max-w-xl rounded-xl border border-amber-200 bg-amber-50 p-6">
          <div className="flex items-start gap-3">
            <AlertCircle className="text-amber-600 flex-shrink-0 mt-0.5" />
            <div>
              <h3 className="font-semibold text-amber-900">Search Console not connected</h3>
              <p className="mt-1 text-sm text-amber-800">
                Connect agileortho.in to pull live impression and query data.
              </p>
              <button
                onClick={connectGsc}
                className="mt-4 bg-amber-600 hover:bg-amber-700 text-white text-sm font-medium px-4 py-2 rounded"
                data-testid="connect-gsc-btn"
              >
                Connect Search Console
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const s = data?.summary || {};
  const tabs = [
    { id: "near_page_one", label: "Near page 1", icon: Target, hint: "Position 5–20", color: "text-amber-700" },
    { id: "quick_wins", label: "Quick wins", icon: Zap, hint: "High impr, low CTR", color: "text-purple-700" },
    { id: "top_winners", label: "Top winners", icon: Award, hint: "Position 1–4", color: "text-emerald-700" },
    { id: "top_pages", label: "Top pages", icon: FileText, hint: "By impressions", color: "text-sky-700" },
  ];

  return (
    <div className="p-8 space-y-6" data-testid="seo-insights-page">
      <header className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">SEO Insights</h1>
          <p className="text-sm text-slate-500 mt-1">
            Live data from Google Search Console — last {days} days.
            <span className="ml-2 inline-flex items-center gap-1 text-xs text-emerald-700">
              <CheckCircle2 size={12} /> Connected
            </span>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="text-sm border rounded px-3 py-1.5 bg-white"
            data-testid="seo-days-select"
          >
            <option value={7}>Last 7 days</option>
            <option value={28}>Last 28 days</option>
            <option value={90}>Last 90 days</option>
          </select>
          <button
            onClick={load}
            className="text-sm text-slate-500 hover:text-slate-700 inline-flex items-center gap-1"
            data-testid="seo-refresh-btn"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
          </button>
        </div>
      </header>

      {/* KPI cards */}
      <section className="grid grid-cols-2 lg:grid-cols-6 gap-4">
        <Kpi label="Impressions" value={s.total_impressions} icon={BarChart3} tone="sky" />
        <Kpi label="Clicks" value={s.total_clicks} icon={TrendingUp} tone="emerald" />
        <Kpi label="Avg CTR" value={s.avg_ctr ? `${(s.avg_ctr * 100).toFixed(2)}%` : "—"} icon={Target} tone="amber" />
        <Kpi label="Avg Position" value={s.avg_position} icon={Award} tone="violet" />
        <Kpi label="Queries" value={s.queries_count} icon={FileText} tone="slate" />
        <Kpi label="Branded share" value={s.branded_share_pct != null ? `${s.branded_share_pct}%` : "—"} icon={CheckCircle2} tone="rose" />
      </section>

      {/* Tabs */}
      <section className="bg-white border rounded-xl shadow-sm overflow-hidden">
        <div className="flex flex-wrap border-b">
          {tabs.map((t) => {
            const count = data?.[t.id]?.length ?? 0;
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`flex items-center gap-2 px-5 py-3 text-sm font-medium border-b-2 transition-colors ${
                  tab === t.id ? "border-[#D4AF37] text-slate-900 bg-slate-50" : "border-transparent text-slate-500 hover:text-slate-700"
                }`}
                data-testid={`seo-tab-${t.id}`}
              >
                <Icon size={14} className={t.color} />
                {t.label}
                <span className="text-xs text-slate-400">({count})</span>
              </button>
            );
          })}
        </div>

        {loading ? (
          <div className="p-12 text-center text-slate-400 text-sm flex items-center justify-center gap-2">
            <Loader2 size={16} className="animate-spin" /> Loading live GSC data...
          </div>
        ) : tab === "top_pages" ? (
          <TopPagesTable rows={data?.top_pages || []} />
        ) : (
          <QueriesTable rows={data?.[tab] || []} onSuggest={suggestPage} tab={tab} />
        )}
      </section>

      {/* Buy-page suggestion modal */}
      {(suggestion || suggestLoading) && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-6"
             onClick={() => !suggestLoading && setSuggestion(null)}>
          <div className="bg-white rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto shadow-2xl"
               onClick={(e) => e.stopPropagation()}>
            <div className="sticky top-0 bg-white border-b px-6 py-4 flex items-center justify-between">
              <div>
                <h3 className="font-semibold text-slate-900">Suggested /buy/[slug] config</h3>
                {suggestion && (
                  <p className="text-xs text-slate-500 mt-0.5">
                    For query: <span className="font-mono">{suggestion.query}</span>
                  </p>
                )}
              </div>
              <button onClick={() => setSuggestion(null)} className="text-slate-400 hover:text-slate-700">
                ✕
              </button>
            </div>
            {suggestLoading ? (
              <div className="p-12 text-center text-slate-400 text-sm">
                <Loader2 size={16} className="animate-spin inline mr-2" /> Generating suggestion...
              </div>
            ) : suggestion ? (
              <div className="p-6 space-y-4">
                <div className="bg-sky-50 border border-sky-200 text-sky-900 text-sm rounded p-3">
                  {suggestion.instructions}
                </div>
                <div className="relative">
                  <pre className="bg-slate-900 text-slate-100 text-xs rounded p-4 overflow-x-auto max-h-96"
                       data-testid="buy-suggestion-json">
{JSON.stringify(suggestion.config_snippet, null, 2)}
                  </pre>
                  <button
                    onClick={() => copyToClipboard(JSON.stringify(suggestion.config_snippet, null, 2))}
                    className="absolute top-3 right-3 bg-white/10 hover:bg-white/20 text-white text-xs px-2 py-1 rounded inline-flex items-center gap-1"
                    data-testid="copy-suggestion-btn"
                  >
                    <Copy size={12} /> Copy
                  </button>
                </div>
                <p className="text-xs text-slate-500">
                  After pasting into <code className="bg-slate-100 px-1 rounded">/next-app/lib/buyPages.js</code>,
                  redeploy to ship the new landing page at{" "}
                  <code className="bg-slate-100 px-1 rounded">/buy/{suggestion.config_snippet.slug}</code>.
                </p>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}

function Kpi({ label, value, icon: Icon, tone }) {
  const tones = {
    sky: "border-sky-200 bg-sky-50 text-sky-900",
    emerald: "border-emerald-200 bg-emerald-50 text-emerald-900",
    amber: "border-amber-200 bg-amber-50 text-amber-900",
    violet: "border-violet-200 bg-violet-50 text-violet-900",
    slate: "border-slate-200 bg-white text-slate-900",
    rose: "border-rose-200 bg-rose-50 text-rose-900",
  };
  return (
    <div className={`border rounded-xl p-4 ${tones[tone]}`}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wide opacity-70">{label}</span>
        <Icon size={14} className="opacity-50" />
      </div>
      <div className="text-2xl font-semibold mt-1.5">{value ?? "—"}</div>
    </div>
  );
}

function QueriesTable({ rows, onSuggest, tab }) {
  if (!rows?.length) {
    return <div className="p-12 text-center text-slate-400 text-sm">No queries in this bucket — try a longer date range.</div>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-slate-600 text-xs uppercase tracking-wide">
          <tr>
            <th className="text-left px-5 py-3 font-medium">Query</th>
            <th className="text-right px-3 py-3 font-medium">Impr.</th>
            <th className="text-right px-3 py-3 font-medium">Clicks</th>
            <th className="text-right px-3 py-3 font-medium">CTR</th>
            <th className="text-right px-3 py-3 font-medium">Position</th>
            <th className="text-left px-3 py-3 font-medium">Landing page</th>
            <th className="text-right px-5 py-3 font-medium">Action</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((q, i) => (
            <tr key={`${q.query}-${i}`} className="border-t hover:bg-slate-50">
              <td className="px-5 py-2.5 text-slate-900 font-medium">{q.query}</td>
              <td className="px-3 py-2.5 text-right text-slate-700">{q.impressions}</td>
              <td className="px-3 py-2.5 text-right text-slate-700">{q.clicks}</td>
              <td className="px-3 py-2.5 text-right text-slate-700">{(q.ctr * 100).toFixed(2)}%</td>
              <td className="px-3 py-2.5 text-right">
                <span className={`inline-block text-xs font-semibold px-2 py-0.5 rounded ${
                  q.position < 5 ? "bg-emerald-100 text-emerald-700"
                  : q.position <= 10 ? "bg-amber-100 text-amber-700"
                  : "bg-slate-100 text-slate-600"
                }`}>
                  {q.position}
                </span>
              </td>
              <td className="px-3 py-2.5 text-xs text-slate-500">
                {q.pages?.[0] ? (
                  <a href={q.pages[0]} target="_blank" rel="noreferrer"
                     className="hover:text-slate-900 inline-flex items-center gap-1 max-w-xs truncate">
                    {q.pages[0].replace("https://www.agileortho.in", "")}
                    <ExternalLink size={10} />
                  </a>
                ) : "—"}
              </td>
              <td className="px-5 py-2.5 text-right">
                <button
                  onClick={() => onSuggest(q.query)}
                  className="text-xs text-[#2DD4BF] hover:text-[#14B8A6] font-medium inline-flex items-center gap-1"
                  data-testid={`suggest-buy-${tab}-${i}`}
                  title="Generate a /buy/[slug] config for this query"
                >
                  <Clipboard size={11} /> Suggest page
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TopPagesTable({ rows }) {
  if (!rows?.length) {
    return <div className="p-12 text-center text-slate-400 text-sm">No page data yet.</div>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-slate-600 text-xs uppercase tracking-wide">
          <tr>
            <th className="text-left px-5 py-3 font-medium">Page</th>
            <th className="text-right px-3 py-3 font-medium">Impr.</th>
            <th className="text-right px-3 py-3 font-medium">Clicks</th>
            <th className="text-right px-3 py-3 font-medium">CTR</th>
            <th className="text-right px-5 py-3 font-medium">Avg Pos.</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p, i) => (
            <tr key={`${p.page}-${i}`} className="border-t hover:bg-slate-50">
              <td className="px-5 py-2.5 text-slate-900">
                <a href={p.page} target="_blank" rel="noreferrer"
                   className="hover:underline inline-flex items-center gap-1">
                  {p.page.replace("https://www.agileortho.in", "").replace("http://www.agileortho.in", "")}
                  <ExternalLink size={11} className="text-slate-400" />
                </a>
              </td>
              <td className="px-3 py-2.5 text-right text-slate-700">{p.impressions}</td>
              <td className="px-3 py-2.5 text-right text-slate-700">{p.clicks}</td>
              <td className="px-3 py-2.5 text-right text-slate-700">{(p.ctr * 100).toFixed(2)}%</td>
              <td className="px-5 py-2.5 text-right">
                <span className={`inline-block text-xs font-semibold px-2 py-0.5 rounded ${
                  p.position < 5 ? "bg-emerald-100 text-emerald-700"
                  : p.position <= 10 ? "bg-amber-100 text-amber-700"
                  : "bg-slate-100 text-slate-600"
                }`}>
                  {p.position}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
