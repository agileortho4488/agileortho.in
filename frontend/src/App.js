import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "sonner";
import { AdminLayout } from "./components/layout/AdminLayout";
import AdminLogin from "./pages/AdminLogin";
import AdminDashboard from "./pages/AdminDashboard";
import AdminProductsHub from "./pages/AdminProductsHub";
import AdminMarketingHub from "./pages/AdminMarketingHub";
import "./App.css";

/**
 * Agile Ortho — Internal Admin Console
 *
 * Simplified Feb-2026 navigation:
 *   /admin            → Overview (compact dashboard)
 *   /admin/products   → Products hub (Catalog / CSV / Brochures / Review)
 *   /admin/marketing  → Marketing hub (Pipeline / Leads / Campaigns / AI & WA / Insights)
 *
 * All previous deep routes (/admin/leads, /admin/outbound, /admin/ai, …) are
 * preserved as redirects into the new hubs so saved bookmarks keep working.
 */
function App() {
  return (
    <BrowserRouter>
      <Toaster position="top-right" richColors closeButton />
      <Routes>
        <Route path="/" element={<Navigate to="/admin/login" replace />} />
        <Route path="/admin/login" element={<AdminLogin />} />

        <Route element={<AdminLayout />}>
          <Route path="/admin" element={<AdminDashboard />} />
          <Route path="/admin/products" element={<AdminProductsHub />} />
          <Route path="/admin/marketing" element={<AdminMarketingHub />} />

          {/* Legacy redirects — preserve old bookmarks */}
          <Route path="/admin/pipeline"          element={<Navigate to="/admin/marketing?tab=pipeline" replace />} />
          <Route path="/admin/leads"             element={<Navigate to="/admin/marketing?tab=leads" replace />} />
          <Route path="/admin/analytics"         element={<Navigate to="/admin/marketing?tab=insights&sub=analytics" replace />} />
          <Route path="/admin/imports"           element={<Navigate to="/admin/products?tab=imports" replace />} />
          <Route path="/admin/whatsapp"          element={<Navigate to="/admin/marketing?tab=ai-wa&sub=wa" replace />} />
          <Route path="/admin/review"            element={<Navigate to="/admin/products?tab=review" replace />} />
          <Route path="/admin/knowledge-graph"   element={<Navigate to="/admin/marketing?tab=insights&sub=kg" replace />} />
          <Route path="/admin/whatsapp-funnel"   element={<Navigate to="/admin/marketing?tab=ai-wa&sub=funnel" replace />} />
          <Route path="/admin/market-intelligence" element={<Navigate to="/admin/marketing?tab=insights&sub=intel" replace />} />
          <Route path="/admin/outbound"          element={<Navigate to="/admin/marketing?tab=outbound" replace />} />
          <Route path="/admin/ai"                element={<Navigate to="/admin/marketing?tab=ai-wa&sub=ai" replace />} />
          <Route path="/admin/brochures"         element={<Navigate to="/admin/products?tab=brochures" replace />} />
          <Route path="/admin/seo-insights"      element={<Navigate to="/admin/marketing?tab=insights&sub=seo" replace />} />
        </Route>

        <Route
          path="*"
          element={
            <div className="min-h-screen flex items-center justify-center bg-[#0A0A0A] font-[Manrope]">
              <div className="text-center">
                <h1 className="text-6xl font-bold text-white/20">404</h1>
                <p className="text-white/50 mt-2">
                  This area is for admin only. Looking for the public site?
                </p>
                <a
                  href="https://agileortho.in"
                  className="text-sm text-[#D4AF37] font-medium mt-3 inline-block hover:text-[#F2C94C]"
                >
                  Go to agileortho.in →
                </a>
                <p className="mt-4">
                  <a
                    href="/admin/login"
                    className="text-sm text-[#2DD4BF] font-medium hover:text-[#5EEAD4]"
                  >
                    Admin Login →
                  </a>
                </p>
              </div>
            </div>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
