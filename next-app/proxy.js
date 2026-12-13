import { NextResponse } from "next/server";

// agileortho.in is retired (founder, 13-Dec-2026): every address goes to
// agilehealthcare.in with a permanent redirect. Old product/buy/guide pages go
// to the matching device page when one exists; everything else to the home page.
// Old backend files (/api/files/*) answer 410 Gone so search engines drop them.

const TARGET = "https://www.agilehealthcare.in";

// Device pages on agilehealthcare.in (from its sitemap, 13-Dec-2026).
const DEVICES = `absorbable-haemostat acetabular-cup airway-balloon-catheter artery-forceps arthroscope arthroscopy-cannula arthroscopy-shaver-blade arthroscopy-system av-fistula-needle balloon-catheter bilevel-machine biliary-stent bioresorbable-coronary-scaffold bipolar-hip-prosthesis blood-collection-tube blood-grouping-reagent blood-test-analyser bone-cement bone-graft-substitute bone-retractor bone-staple bone-tamp bone-wax breathing-circuit breathing-filter buttress-plate bypass-cannula calcaneal-plate cancellous-screw cannulated-screw catheter-mount cement-restrictor central-venous-catheter circular-stapler clavicle-plate coagulation-analyser coronary-stent cortical-screw cpap-machine cpap-mask cranial-fixation-plate csf-shunt dialyser disinfectant-test-strip distal-femur-locking-plate distal-fibula-locking-plate distal-humerus-locking-plate distal-radius-locking-plate distal-tibia-locking-plate elastic-nail electrolyte-analyser elisa-reader elisa-test-kit embolisation-coil embolisation-particles endocutter endocutter-reload endotracheal-tube ent-laser epidural-needle-and-catheter eustachian-tube-balloon-catheter external-fixator femoral-head flexible-ureteroscope gauze-swab guide-wire haemodialysis-catheter haemorrhoid-stapler hand-rub hand-rub-dispenser hba1c-analyser headless-compression-screw hernia-mesh hernia-mesh-fixation-device hip-femoral-stem hip-replacement-instrument-set holmium-laser humeral-nail immunoassay-analyser incise-drape instrument-disinfectant interbody-cage interference-screw interlocking-screw intra-aortic-balloon-catheter intracoronary-shunt intramedullary-femoral-nail intrauterine-contraceptive-device intrauterine-tamponade-balloon introducer-sheath k-wire knee-replacement-instrument-set lab-centrifuge lab-reagents laparoscopic-robotic-system leg-positioner ligating-clip ligature-loop liquid-embolic-agent combination-hole-locking-plate locking-screw mechanical-heart-valve meniscal-repair-device microcatheter microdebrider-blade mini-fragment-plate mitral-valve-clip nailing-instrument-set nasal-oxygen-cannula nasal-packing nasal-splint nasogastric-feeding-tube needle-holder needle-free-connector negative-pressure-wound-therapy-device nephrostomy-dilator off-pump-heart-stabiliser olecranon-plate one-third-tubular-plate oropharyngeal-airway orthopaedic-robotic-system ostomy-bag oxygen-and-anaesthesia-mask oxygen-concentrator oxygenator pedicle-screw peripheral-balloon-catheter peripheral-stent plating-instrument-set pressure-monitoring-line procedure-drape-pack prosthetic-heart-valve proximal-femoral-nail proximal-humerus-locking-plate proximal-tibia-locking-plate pulse-lavage-system rapid-test-kit reconstruction-plate resuscitation-bag revision-knee-implant rf-plasma-system shoe-cover sinus-balloon-dilation-system skin-adhesive skin-preparation-solution skin-stapler sleep-test-device sliding-hip-screw spinal-needle spinal-rod steinmann-pin sterilisation-wrap sternal-wire stone-basket suprapubic-catheter surface-disinfectant surgical-cap surgical-clipper surgical-diode-laser surgical-drape surgical-glove surgical-gown surgical-hand-scrub surgical-helmet-system surgical-mask surgical-needle surgical-stapler surgical-tourniquet suspensory-fixation-button suture-anchor suture-passer suture-with-needle table-cover temporary-pacing-wire tibial-nail tissue-expander total-hip-implant total-knee-implant tracheal-t-tube tracheostomy-tube transcatheter-aortic-valve trocar-and-cannula tympanostomy-tube ultrasonic-surgical-system unicompartmental-knee-implant ureteral-access-sheath ureteral-catheter ureteral-dilator ureteral-stent urethral-dilator urinary-catheter urine-container urology-guide-wire uterine-manipulator vascular-closure-device vascular-graft video-otoscope wound-drain wound-dressing yankauer-suction-tube`.split(" ");

// Old catalog divisions -> department pages.
const DIVISIONS = {
  trauma: "/departments/orthopaedics",
  "joint-replacement": "/departments/orthopaedics",
  "sports-medicine": "/departments/orthopaedics",
  "endo-surgery": "/departments/endo-surgery",
  diagnostics: "/departments/laboratory-diagnostics",
  "infection-prevention": "/departments/ot-infection-control",
  cardiovascular: "/departments/cardiology",
  ent: "/departments/ent",
  urology: "/departments/urology",
  "critical-care": "/departments/critical-care",
  "peripheral-intervention": "/departments/vascular",
};

// Old /buy and /guides landing pages are about a category, not one device:
// first keyword found wins.
const KEYWORDS = [
  ["knee", "/devices/total-knee-implant"],
  ["hip", "/devices/total-hip-implant"],
  ["stent", "/devices/coronary-stent"],
  ["anchor", "/devices/suture-anchor"],
  ["nail", "/devices/intramedullary-femoral-nail"],
  ["spine", "/departments/spine"],
  ["joint", "/departments/orthopaedics"],
  ["trauma", "/departments/orthopaedics"],
  ["sport", "/departments/orthopaedics"],
  ["ortho", "/departments/orthopaedics"],
  ["cardi", "/departments/cardiology"],
  ["diagnostic", "/departments/laboratory-diagnostics"],
  ["endo-surgery", "/departments/endo-surgery"],
  ["urolog", "/departments/urology"],
  ["ent-", "/departments/ent"],
  ["critical-care", "/departments/critical-care"],
  ["infection", "/departments/ot-infection-control"],
];

const PAGES = { "/about": "/about", "/contact": "/contact", "/catalog": "/devices", "/full-range": "/devices", "/buy": "/devices", "/districts": "/how-we-deliver" };

// Words -> comparable tokens: lowercase, British spelling, drop plural "s".
function tokens(s) {
  return s
    .toLowerCase()
    .replace(/orthopedic/g, "orthopaedic")
    .replace(/hemo/g, "haemo")
    .replace(/steriliz/g, "sterilis")
    .split(/[^a-z0-9]+/)
    .filter(Boolean)
    .map((t) => (t.length > 3 && t.endsWith("s") && !t.endsWith("ss") ? t.slice(0, -1) : t));
}
const DEVICE_TOKENS = DEVICES.map((d) => [d, tokens(d)]);

// Best device page whose every word appears in the old slug (most words wins).
export function matchDevice(slug) {
  const have = new Set(tokens(slug));
  let best = null;
  let bestLen = 0;
  for (const [d, t] of DEVICE_TOKENS) {
    if (t.length > bestLen && t.every((w) => have.has(w))) {
      best = d;
      bestLen = t.length;
    }
  }
  return best ? `/devices/${best}` : null;
}

export function targetPath(pathname) {
  const path = pathname.replace(/\/+$/, "") || "/";
  if (PAGES[path]) return PAGES[path];
  if (path.startsWith("/districts/")) return "/how-we-deliver";
  const div = path.match(/^\/catalog\/([^/]+)$/);
  if (div && div[1] !== "products") return DIVISIONS[div[1]] || "/devices";
  const page = path.match(/^\/(?:catalog\/products|buy|guides)\/([^/]+)$/);
  if (page) {
    const device = matchDevice(page[1]);
    if (device) return device;
    if (!path.startsWith("/catalog/")) {
      const kw = KEYWORDS.find(([k]) => page[1].includes(k));
      if (kw) return kw[1];
    }
  }
  return "/";
}

export function proxy(request) {
  const { pathname } = request.nextUrl;
  if (pathname.startsWith("/api/files/")) {
    return new NextResponse("Gone", {
      status: 410,
      headers: { "X-Robots-Tag": "noindex, noimageindex", "Cache-Control": "public, max-age=86400" },
    });
  }
  return NextResponse.redirect(TARGET + targetPath(pathname), 308);
}

export const config = { matcher: ["/:path*"] };
