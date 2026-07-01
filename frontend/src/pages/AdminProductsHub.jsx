import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Package, FileUp, FileText, ClipboardCheck, Zap } from "lucide-react";
import AdminProducts from "./AdminProducts";
import AdminImports from "./AdminImports";
import AdminBrochures from "./AdminBrochures";
import AdminReview from "./AdminReview";
import ReclassSuggestions from "./ReclassSuggestions";

const ReviewQueueTab = () => (
  <>
    <ReclassSuggestions />
    <AdminReview />
  </>
);

const TABS = [
  { id: "catalog",   label: "Catalog",     icon: Package,        Component: AdminProducts },
  { id: "imports",   label: "CSV Import",  icon: FileUp,         Component: AdminImports },
  { id: "brochures", label: "Brochures",   icon: FileText,       Component: AdminBrochures },
  { id: "review",    label: "Review Queue", icon: ClipboardCheck, Component: ReviewQueueTab },
];

export default function AdminProductsHub() {
  const loc = useLocation();
  const nav = useNavigate();
  const initial = new URLSearchParams(loc.search).get("tab") || "catalog";
  const [tab, setTab] = useState(initial);
  const Active = (TABS.find((t) => t.id === tab) || TABS[0]).Component;

  const switchTab = (id) => {
    setTab(id);
    nav(`/admin/products?tab=${id}`, { replace: true });
  };

  return (
    <div data-testid="admin-products-hub">
      <SubNav tab={tab} switchTab={switchTab} />
      <div className="bg-white">
        <Active />
      </div>
    </div>
  );
}

function SubNav({ tab, switchTab }) {
  return (
    <div className="bg-white border-b border-slate-200 sticky top-0 z-30">
      <div className="px-8 pt-6 pb-0">
        <div className="flex items-center gap-2 mb-1">
          <h2 className="text-lg font-bold text-slate-900">Products</h2>
          <span className="text-xs text-slate-400 inline-flex items-center gap-1">
            <Zap size={11} /> Auto-refined from your uploads — no manual edits required
          </span>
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
              data-testid={`products-tab-${t.id}`}
            >
              <Icon size={14} /> {t.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
