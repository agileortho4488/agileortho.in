import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Kanban, Users, Send, Brain, Target, Zap } from "lucide-react";
import AdminPipeline from "./AdminPipeline";
import AdminLeads from "./AdminLeads";
import AdminOutbound from "./AdminOutbound";
import AdminAIHandler from "./AdminAIHandler";
import AdminWhatsApp from "./AdminWhatsApp";
import AdminWhatsAppFunnel from "./AdminWhatsAppFunnel";
import AdminSeoInsights from "./AdminSeoInsights";
import AdminAnalytics from "./AdminAnalytics";
import AdminMarketIntelligence from "./AdminMarketIntelligence";
import AdminKnowledgeGraph from "./AdminKnowledgeGraph";

// ── Outer tab (5) → some have inner sub-tab (Insights, AI & WhatsApp) ────────
const TABS = [
  { id: "pipeline", label: "Pipeline", icon: Kanban, Component: AdminPipeline },
  { id: "leads",    label: "Leads",    icon: Users,  Component: AdminLeads },
  { id: "outbound", label: "Campaigns", icon: Send,  Component: AdminOutbound,
    hint: "Automated daily outbound — runs on cron, zero manual work" },
  { id: "ai-wa",    label: "AI & WhatsApp", icon: Brain,
    inner: [
      { id: "ai",      label: "AI Handler",   Component: AdminAIHandler },
      { id: "wa",      label: "Conversations", Component: AdminWhatsApp },
      { id: "funnel",  label: "Funnel rules", Component: AdminWhatsAppFunnel },
    ] },
  { id: "insights", label: "Insights", icon: Target,
    inner: [
      { id: "seo",     label: "SEO (GSC)",    Component: AdminSeoInsights },
      { id: "analytics", label: "Analytics",  Component: AdminAnalytics },
      { id: "intel",   label: "Market Intel", Component: AdminMarketIntelligence },
      { id: "kg",      label: "Knowledge Graph", Component: AdminKnowledgeGraph },
    ] },
];

export default function AdminMarketingHub() {
  const loc = useLocation();
  const nav = useNavigate();
  const sp = new URLSearchParams(loc.search);
  const [tab, setTab] = useState(sp.get("tab") || "pipeline");
  const [inner, setInner] = useState(sp.get("sub") || "");

  const switchTab = (id) => {
    const cfg = TABS.find((t) => t.id === id);
    setTab(id);
    const defaultInner = cfg?.inner?.[0]?.id || "";
    setInner(defaultInner);
    nav(`/admin/marketing?tab=${id}${defaultInner ? `&sub=${defaultInner}` : ""}`, { replace: true });
  };
  const switchInner = (id) => {
    setInner(id);
    nav(`/admin/marketing?tab=${tab}&sub=${id}`, { replace: true });
  };

  const cfg = TABS.find((t) => t.id === tab) || TABS[0];
  const Active = cfg.inner
    ? (cfg.inner.find((s) => s.id === inner) || cfg.inner[0]).Component
    : cfg.Component;

  return (
    <div data-testid="admin-marketing-hub">
      {/* Outer tab bar */}
      <div className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="px-8 pt-6 pb-0">
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-lg font-bold text-slate-900">Marketing & Leads</h2>
            {cfg.hint && (
              <span className="text-xs text-slate-400 inline-flex items-center gap-1">
                <Zap size={11} /> {cfg.hint}
              </span>
            )}
          </div>
        </div>
        <div className="px-8 flex flex-wrap gap-0">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => switchTab(t.id)}
                className={`inline-flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
                  active
                    ? "border-[#D4AF37] text-slate-900"
                    : "border-transparent text-slate-500 hover:text-slate-700"
                }`}
                data-testid={`marketing-tab-${t.id}`}
              >
                <Icon size={14} /> {t.label}
              </button>
            );
          })}
        </div>
        {/* Inner pill-row (only when cfg has inner tabs) */}
        {cfg.inner && (
          <div className="px-8 py-2 bg-slate-50/60 border-t border-slate-100 flex flex-wrap gap-2">
            {cfg.inner.map((s) => {
              const active = (inner || cfg.inner[0].id) === s.id;
              return (
                <button
                  key={s.id}
                  onClick={() => switchInner(s.id)}
                  className={`px-3 py-1 text-xs font-medium rounded-full transition-colors ${
                    active
                      ? "bg-slate-900 text-white"
                      : "bg-white border border-slate-200 text-slate-600 hover:border-slate-300"
                  }`}
                  data-testid={`marketing-sub-${s.id}`}
                >
                  {s.label}
                </button>
              );
            })}
          </div>
        )}
      </div>
      <div className="bg-white">
        <Active />
      </div>
    </div>
  );
}
