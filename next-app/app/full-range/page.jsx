import Link from "next/link";
import {
  ArrowRight, MessageCircle, ShieldCheck, Truck,
  Bone, HeartPulse, Activity, Microscope, Scissors,
  Wrench, Dumbbell, EarOff, Droplets, Heart, GitBranch, Cpu,
} from "lucide-react";
import { getDivisions } from "@/lib/api";
import { FadeUp, StaggerContainer, StaggerItem } from "@/components/Motion";

export const revalidate = 3600;

const DIVISION_ICONS = {
  Trauma: Bone,
  "Joint Replacement": Activity,
  Spine: Bone,
  "Sports Medicine": Dumbbell,
  Instruments: Wrench,
  Cardiovascular: HeartPulse,
  "Peripheral Intervention": GitBranch,
  ENT: EarOff,
  Urology: Droplets,
  "Critical Care": Heart,
  Diagnostics: Microscope,
  "Infection Prevention": ShieldCheck,
  "Endo Surgery": Scissors,
  Robotics: Cpu,
};

const ORTHO_CORE = ["Trauma", "Joint Replacement", "Spine", "Sports Medicine", "Instruments"];

export const metadata = {
  title: "Full Meril Range — Orthopedics, Cardiovascular, Diagnostics & More",
  description:
    "Agile Healthcare is an orthopedic-first Meril distributor in Telangana. Beyond our core trauma, joint replacement, spine and sports medicine lines, we supply the complete Meril range — cardiovascular, diagnostics, endo-surgery, ENT, urology, critical care and infection prevention — to hospitals across all 33 districts.",
  alternates: { canonical: "/full-range" },
};

export default async function FullRangePage() {
  const r = await getDivisions();
  const divisions = r?.divisions || [];
  const total = r?.total_products || divisions.reduce((s, d) => s + (d.product_count || 0), 0);

  const ortho = divisions
    .filter((d) => ORTHO_CORE.includes(d.name))
    .sort((a, b) => ORTHO_CORE.indexOf(a.name) - ORTHO_CORE.indexOf(b.name));
  const wider = divisions
    .filter((d) => !ORTHO_CORE.includes(d.name))
    .sort((a, b) => (b.product_count || 0) - (a.product_count || 0));

  const breadcrumbs = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "Home", item: "https://www.agileortho.in" },
      { "@type": "ListItem", position: 2, name: "Full Meril Range", item: "https://www.agileortho.in/full-range" },
    ],
  };

  const Card = (div) => {
    const Icon = DIVISION_ICONS[div.name] || Bone;
    return (
      <StaggerItem key={div.slug || div.name}>
        <Link
          href={`/catalog/${div.slug || div.name.toLowerCase().replace(/\s+/g, "-")}`}
          className="group card-premium rounded-sm p-6 block hover-lift"
          data-testid={`fullrange-div-${div.slug}`}
        >
          <div className="flex items-start justify-between mb-4">
            <div className="w-11 h-11 rounded-sm bg-[#D4AF37]/10 border border-[#D4AF37]/20 flex items-center justify-center group-hover:border-[#D4AF37]/40 transition-colors">
              <Icon size={19} strokeWidth={1.5} className="text-[#D4AF37]" />
            </div>
            <span className="text-xs font-bold text-[#2DD4BF] bg-[#2DD4BF]/10 px-2 py-0.5 rounded">
              {div.product_count} SKUs
            </span>
          </div>
          <h3 className="text-base font-medium text-white group-hover:text-[#D4AF37] transition-colors" style={{ fontFamily: "Outfit" }}>
            {div.name}
          </h3>
          <div className="mt-3 flex flex-wrap gap-1">
            {(div.categories || []).slice(0, 3).map((c) => (
              <span key={c} className="text-[10px] bg-white/5 text-white/55 px-1.5 py-0.5 rounded">{c}</span>
            ))}
          </div>
        </Link>
      </StaggerItem>
    );
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A]" data-testid="full-range-page">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbs) }} />

      {/* Hero */}
      <section className="border-b border-white/[0.06] py-16 sm:py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6 text-center">
          <div className="flex items-center justify-center gap-3 mb-4">
            <span className="h-px w-8 bg-[#D4AF37]" />
            <span className="text-xs font-bold text-[#D4AF37] tracking-[0.2em] uppercase">Orthopedics-first · Full Meril range</span>
            <span className="h-px w-8 bg-[#D4AF37]" />
          </div>
          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-light tracking-tight text-white" style={{ fontFamily: "Outfit" }}>
            Beyond Orthopedics — the <span className="text-[#D4AF37] font-medium">Complete Meril</span> Portfolio
          </h1>
          <p className="mt-5 text-sm sm:text-base text-white/60 leading-relaxed max-w-2xl mx-auto">
            Orthopedic implants are our specialty — but as an authorized Meril Life Sciences master franchise, we supply <span className="text-white font-medium">{total}+</span> products across <span className="text-white font-medium">{divisions.length}</span> divisions to hospitals across all 33 Telangana districts. Nothing is out of reach.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <a
              href="https://wa.me/917416521222?text=Hi%2C%20please%20share%20the%20complete%20Meril%20range%20catalog."
              target="_blank" rel="noreferrer"
              className="group inline-flex items-center gap-2 bg-[#D4AF37] hover:bg-[#F2C94C] text-black font-semibold rounded-sm px-7 py-3.5 text-sm transition-all"
              data-testid="fullrange-cta-wa"
            >
              <MessageCircle size={14} /> Request Full Catalog
            </a>
            <Link href="/catalog" className="inline-flex items-center gap-2 border border-white/15 hover:border-[#D4AF37]/40 hover:bg-white/5 text-white font-medium rounded-sm px-7 py-3.5 text-sm transition-all">
              Browse All Products <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </section>

      {/* Orthopedics core */}
      <section className="py-14 sm:py-20 bg-[#111]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <FadeUp>
            <div className="mb-8">
              <span className="text-xs font-bold text-[#D4AF37] tracking-[0.2em] uppercase">Our Specialty</span>
              <h2 className="mt-2 text-2xl sm:text-3xl font-medium text-white" style={{ fontFamily: "Outfit" }}>Orthopedics Core</h2>
              <p className="mt-2 text-sm text-white/50 max-w-xl">Trauma fixation, joint replacement, spine and sports medicine — where hospitals across Telangana trust us most.</p>
            </div>
          </FadeUp>
          <StaggerContainer className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {ortho.map(Card)}
          </StaggerContainer>
        </div>
      </section>

      {/* Wider Meril range */}
      <section className="py-14 sm:py-20 bg-[#0A0A0A] border-t border-white/[0.06]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <FadeUp>
            <div className="mb-8">
              <span className="text-xs font-bold text-[#2DD4BF] tracking-[0.2em] uppercase">Also Available</span>
              <h2 className="mt-2 text-2xl sm:text-3xl font-medium text-white" style={{ fontFamily: "Outfit" }}>The Wider Meril Range</h2>
              <p className="mt-2 text-sm text-white/50 max-w-xl">Cardiovascular, diagnostics, endo-surgery, ENT, urology, critical care and infection prevention — the full Meril portfolio, delivered on the same terms.</p>
            </div>
          </FadeUp>
          <StaggerContainer className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {wider.map(Card)}
          </StaggerContainer>
        </div>
      </section>

      {/* Trust strip */}
      <section className="py-12 bg-[#0D0D0D] border-t border-white/[0.06]">
        <div className="mx-auto max-w-4xl px-4 sm:px-6 grid sm:grid-cols-2 gap-6">
          <div className="flex items-start gap-3">
            <ShieldCheck size={20} className="text-[#2DD4BF] shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-semibold text-white">CDSCO-approved, ISO 13485</h3>
              <p className="text-xs text-white/50 mt-1">Every device across every division ships with regulatory documents, GST invoices and lot traceability.</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <Truck size={20} className="text-[#2DD4BF] shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-semibold text-white">24h delivery across Telangana</h3>
              <p className="text-xs text-white/50 mt-1">Usually in stock in Hyderabad, with next-day delivery to hospitals in all 33 districts.</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
