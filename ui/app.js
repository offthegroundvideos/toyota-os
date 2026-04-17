const screens = {
  "mission-control": {
    eyebrow: "Mission Control",
    title: "Human-reviewed sales operating surface",
    subcopy: "Live Toyota OS data from Postgres, with intake, queue, and activity surfaces wired to the local UI server."
  },
  "finance-desk": {
    eyebrow: "Finance Desk",
    title: "Deal structure and jacket readiness",
    subcopy: "Track payment structure, backend opportunity, RouteOne prep, and what still needs to be completed before delivery."
  },
  "routeone-board": {
    eyebrow: "RouteOne Board",
    title: "Compliance and lender workflow",
    subcopy: "Track application stage, stips, and lender actions without exposing raw bureau or ID data."
  },
  "deal-jacket": {
    eyebrow: "Deal Jacket Tracker",
    title: "Docs, prints, and Tekion readiness",
    subcopy: "Keep the jacket clean, print-ready, and upload-ready before delivery."
  },
  "approval-queue": {
    eyebrow: "Approval Queue",
    title: "Pending human review before send",
    subcopy: "Every outbound first-touch draft should land here before any message safety or dispatch workflow takes over."
  },
  leads: {
    eyebrow: "Lead Detail",
    title: "Canonical lead records from Toyota OS",
    subcopy: "This screen reads live lead, task, queue, and activity data directly out of Postgres."
  },
  "daily-command": {
    eyebrow: "Daily Command",
    title: "Jack's working day",
    subcopy: "Schedule blocks will populate here as Session 6 and Session 7 planning workflows mature."
  },
  adapters: {
    eyebrow: "Adapters",
    title: "DriveCentric-first CRM adapter",
    subcopy: "The CRM layer now targets DriveCentric first and previews how those payloads normalize into Toyota OS records."
  }
};

const sampleDriveCentricPayload = {
  customer: {
    firstName: "Sarah",
    lastName: "Johnson",
    cellPhone: "(707) 555-0199",
    email: "sarah.j@email.com"
  },
  lead: {
    id: "dc-1001",
    source: "DriveCentric Website"
  },
  vehicle: {
    yearMakeModel: "2024 RAV4 XLE"
  },
  notes: {
    latestComment: "Looking to replace her current car. Wants good gas mileage and room for the kids."
  }
};

const sampleResendPayload = {
  full_name: "Test Customer",
  email: "customer@example.com",
  subject: "Toyota follow-up",
  vehicle_interest: "2025 Corolla Hybrid",
  message: "Hi, this is Jack with Toyota. I wanted to follow up and see what questions you have on the Corolla Hybrid."
};

const sampleEnginePrompt = "What's on my agenda for today?";

let appState = {
  missionControl: null,
  leads: [],
  queue: [],
  schedule: [],
  calendar: null,
  googleCalendar: null,
  emailProvider: null,
  adapter: null,
  selectedLeadId: null,
  adapterDelivery: null,
  calendarResult: null,
  emailResult: null,
  backendProfileResult: null,
  backendMenuCopilot: null,
  dealProfileResult: null,
  routeoneResult: null,
  dealJacketResult: null,
  vehicleIntelligenceResult: null,
  paymentQuoteResult: null,
  paymentMatrixResult: null,
  leadDetail: null,
  leadEmailResult: null,
  callIntelligenceResult: null,
  callDraftResult: null,
  callOutcomeResult: null,
  translationResult: null,
  languageProfileResult: null,
  financeDesk: null,
  routeoneBoard: null,
  dealJacket: null,
  engineExamples: [],
  engineResult: null,
  vehicleCatalog: null,
  paymentDraft: null,
  queueFilter: "all",
  voiceSupported: false,
  voiceListening: false,
  voiceSpeaking: false,
  voiceReplyEnabled: true,
  voiceMode: "today",
  voiceUserLine: "",
  voiceAgentLine: "",
  voicePrompts: [],
  conversationHistory: [],
  voiceSignalState: "idle",
  mobileNavExpanded: false,
  todaySummaryCards: [{
    tone: "warm",
    label: "Today",
    title: "Ready for your first prompt",
    text: "Ask for a morning briefing, a workday plan, or who to call first."
  }]
};

let speechRecognition = null;
let speechRecognitionActive = false;
let audioContext = null;
const backendProducts = [
  {
    value: "warranty",
    label: "Warranty",
    category: "Protection",
    monthly_range: [35, 65],
    base_priority: 50,
    fit: ["family", "new", "toyota", "commuter"],
    script: "Lead with warranty when the customer wants peace of mind and a cleaner ownership story.",
    customer_value: "Protects the customer from surprise repair bills after they leave the store."
  },
  {
    value: "service_contract",
    label: "Service Contract",
    category: "Protection",
    monthly_range: [30, 55],
    base_priority: 42,
    fit: ["family", "new", "toyota", "hybrid"],
    script: "Use the service contract to protect future service costs and keep the customer comfortable with the long game.",
    customer_value: "Helps keep maintenance costs predictable so ownership feels easier."
  },
  {
    value: "gap",
    label: "GAP",
    category: "Payment Protection",
    monthly_range: [5, 15],
    base_priority: 58,
    fit: ["finance", "payment", "low down", "fair", "challenged"],
    script: "GAP belongs early when the buyer is payment sensitive or putting little money down.",
    customer_value: "Protects them if the car is totaled or stolen and the loan balance is higher than the insurance payout."
  },
  {
    value: "maintenance",
    label: "Maintenance",
    category: "Convenience",
    monthly_range: [15, 30],
    base_priority: 38,
    fit: ["commuter", "hybrid", "family", "value"],
    script: "Maintenance is an easy value play when the customer wants predictable ownership costs.",
    customer_value: "Keeps routine service predictable and can simplify the first few years of ownership."
  },
  {
    value: "appearance",
    label: "Appearance",
    category: "Protection",
    monthly_range: [10, 20],
    base_priority: 28,
    fit: ["new", "premium", "suv", "truck", "image"],
    script: "Appearance works best when the customer cares about keeping the vehicle looking sharp.",
    customer_value: "Helps preserve the way the vehicle looks and can make it easier to keep clean."
  },
  {
    value: "9h_ceramic",
    label: "9H Ceramic Coating",
    category: "Appearance",
    monthly_range: [20, 45],
    base_priority: 40,
    fit: ["new", "premium", "suv", "truck", "image", "appearance"],
    script: "9H ceramic coating works well when the customer cares about keeping the paint looking sharp and easier to maintain.",
    customer_value: "Helps protect the finish and makes the vehicle easier to wash and keep looking newer."
  },
  {
    value: "tire_wheel",
    label: "Tire & Wheel",
    category: "Protection",
    monthly_range: [12, 25],
    base_priority: 34,
    fit: ["suv", "truck", "awd", "road"],
    script: "Tire and wheel is a strong add-on for customers who drive more, travel more, or want protection from road damage.",
    customer_value: "Protects against common road damage that can turn into unexpected out-of-pocket costs."
  },
  {
    value: "carrx",
    label: "CarRx",
    category: "Protection",
    monthly_range: [8, 18],
    base_priority: 46,
    fit: ["used", "trade", "family", "commuter", "confidence", "value"],
    script: "CarRx is a strong fit when the customer wants extra confidence about the vehicle and an easier ownership story.",
    customer_value: "Adds peace of mind and helps the customer feel more confident about the vehicle they are buying."
  },
  {
    value: "prepaid_service",
    label: "Prepaid Service",
    category: "Convenience",
    monthly_range: [20, 35],
    base_priority: 36,
    fit: ["hybrid", "commuter", "family", "new"],
    script: "Prepaid service keeps the ownership experience simple and can be a clean payment conversation.",
    customer_value: "Lets them lock in maintenance planning and avoid thinking about service at the counter later."
  }
];
const paymentDraftFieldIds = [
  "payment-selling-price",
  "payment-down",
  "payment-trade",
  "payment-fees",
  "payment-tax-rate",
  "payment-term-months",
  "payment-credit-band",
  "payment-credit-score",
  "payment-apr",
  "payment-target-monthly"
];

const byId = (id) => document.getElementById(id);

function isMobileLayout() {
  return window.innerWidth <= 1024;
}

function setMobileNavState(expanded) {
  appState.mobileNavExpanded = expanded;
  const rail = byId("side-rail");
  const toggle = byId("rail-toggle-button");
  if (!rail || !toggle) return;
  const shouldCollapse = isMobileLayout() && !expanded;
  rail.classList.toggle("mobile-collapsed", shouldCollapse);
  rail.classList.toggle("mobile-expanded", isMobileLayout() && expanded);
  toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
  toggle.textContent = expanded ? "Close" : "Menu";
}

function closeMobileNavIfNeeded() {
  if (isMobileLayout() && appState.mobileNavExpanded) {
    setMobileNavState(false);
  }
}

function getDayGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return response.json();
}

function formatTimestamp(value) {
  if (!value) return "No timestamp";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return value;
  }
}

function formatMetric(value, suffix = "") {
  if (value === null || value === undefined || Number.isNaN(value)) return "-";
  if (typeof value === "number") {
    return `${value}${suffix}`;
  }
  return `${value}${suffix}`;
}

function formatUsd(value) {
  const number = Number(value);
  if (value === null || value === undefined || Number.isNaN(number)) return "-";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0
  }).format(number);
}

function leadUnitVelocityScore(lead) {
  const leadScore = Number(lead?.lead_score || 0);
  const urgency = Number(lead?.urgency_score || 0);
  const backend = Number(lead?.backend_interest_score || 0);
  const statusBonus = ["NEW", "ENGAGED", "QUALIFIED"].includes((lead?.status || "").toUpperCase()) ? 15 : 0;
  return leadScore * 20 + urgency * 12 + backend * 0.7 + statusBonus;
}

function financePriorityScore(lead) {
  const readinessWeights = {
    READY: 35,
    PREAPPROVED: 42,
    DISCUSSING: 20,
    CURIOUS: 12
  };
  const backend = Number(lead?.backend_interest_score || 0) * 0.5;
  const velocity = leadUnitVelocityScore(lead) * 0.3;
  const readiness = readinessWeights[(lead?.finance_readiness || "").toUpperCase()] || 0;
  const paymentSignal = Number(lead?.target_monthly_budget || 0) > 0 ? 10 : 0;
  const dealSignal = Number(lead?.sold_at ? 1 : 0) > 0 ? 25 : 0;
  return backend + velocity + readiness + paymentSignal + dealSignal;
}

function describeVehicleIntelligence(result, fallbackProfile = {}) {
  const profile = result?.vehicle_intelligence || fallbackProfile || {};
  const name = profile?.catalog_reference?.display_name || [profile?.desired_make, profile?.desired_model].filter(Boolean).join(" ") || "vehicle";
  if (!profile?.desired_model && !profile?.desired_make) {
    return "Vehicle intelligence will auto-match the lead's vehicle and build a selling script here.";
  }
  const trim = profile?.desired_trim ? ` ${profile.desired_trim}` : "";
  const powertrain = profile?.desired_powertrain ? ` with ${profile.desired_powertrain}` : "";
  const confidence = profile?.vehicle_match_confidence ? ` at ${Math.round(profile.vehicle_match_confidence * 100)}% confidence` : "";
  return `Matched ${name}${trim}${powertrain}${confidence}. Use the selling points and talk track below to guide the conversation.`;
}

function describePaymentQuoteResult(result) {
  if (!result) return "Payment desk results will appear here.";
  if (result.status === "profile_saved") {
    return "Payment profile saved to the lead record. Toyota OS will use those values the next time you quote this customer.";
  }
  const quote = result.quote;
  if (!quote) return "Payment desk results will appear here.";
  return `At ${quote.term_months} months with ${formatUsd(quote.down_payment)} down and ${quote.credit_tier?.label || "estimated credit"}, this pencils around ${formatUsd(quote.monthly_payment)} a month. Confirm APR, taxes, fees, and lender approval before presenting it as final.`;
}

function getCurrentPaymentDraft() {
  const priceInput = byId("payment-selling-price");
  if (!priceInput) return appState.paymentDraft || null;
  return {
    leadId: appState.selectedLeadId,
    selling_price: priceInput.value,
    down_payment: byId("payment-down")?.value || "",
    trade_in_credit: byId("payment-trade")?.value || "",
    fees: byId("payment-fees")?.value || "",
    tax_rate: byId("payment-tax-rate")?.value || "",
    term_months: byId("payment-term-months")?.value || "",
    credit_band: byId("payment-credit-band")?.value || "",
    credit_score: byId("payment-credit-score")?.value || "",
    apr: byId("payment-apr")?.value || "",
    target_monthly_budget: byId("payment-target-monthly")?.value || ""
  };
}

function buildPaymentDraft(lead, vehicleIntelligence) {
  const creditTiers = vehicleIntelligence.credit_tiers || appState.vehicleCatalog?.credit_tiers || [];
  const leadCreditBand = lead.estimated_credit_band || "UNKNOWN";
  const tierMatch = creditTiers.find((tier) => tier.band === leadCreditBand);
  const existing = appState.paymentDraft?.leadId === lead.id ? appState.paymentDraft : null;
  return {
    leadId: lead.id,
    selling_price: existing?.selling_price ?? vehicleIntelligence.catalog_reference?.base_msrp ?? "",
    down_payment: existing?.down_payment ?? (lead.target_down_payment ?? ""),
    trade_in_credit: existing?.trade_in_credit ?? "",
    fees: existing?.fees ?? "85",
    tax_rate: existing?.tax_rate ?? "8.75",
    term_months: existing?.term_months ?? (lead.payment_term_months || "72"),
    credit_band: existing?.credit_band ?? leadCreditBand,
    credit_score: existing?.credit_score ?? (lead.estimated_credit_score || ""),
    apr: existing?.apr ?? (lead.estimated_apr || tierMatch?.default_apr || ""),
    target_monthly_budget: existing?.target_monthly_budget ?? (lead.target_monthly_budget ?? "")
  };
}

function formatMonthlyImpactRange(range = []) {
  if (!Array.isArray(range) || range.length < 2) return "Monthly impact varies";
  const [minValue, maxValue] = range;
  const min = Number(minValue);
  const max = Number(maxValue);
  if (Number.isNaN(min) || Number.isNaN(max)) return "Monthly impact varies";
  return `${formatUsd(min)}-${formatUsd(max)} / mo est.`;
}

function buildBackendMenuCopilot(lead = {}, vehicleIntelligence = {}) {
  if (!lead?.id) {
    return {
      strategy_label: "Select a lead",
      strategy_reason: "Choose a lead first and Toyota OS will build a backend menu around the customer, vehicle, and payment lane.",
      opening_script: "Select a lead to see the backend menu copilot.",
      objection_response: "Once a lead is selected, Toyota OS will suggest how to position warranty, GAP, and the rest of the menu.",
      next_step: "Open a lead to build the menu.",
      estimated_lift: "$0-$0 / mo est.",
      recommended_products: [],
      menu_order: [],
      signals: {}
    };
  }

  const corpus = [
    lead.vehicle_interest,
    lead.ai_summary,
    lead.next_action,
    lead.notes_raw,
    vehicleIntelligence.catalog_reference?.display_name,
    vehicleIntelligence.desired_make,
    vehicleIntelligence.desired_model,
    vehicleIntelligence.desired_trim,
    vehicleIntelligence.desired_body_style,
    vehicleIntelligence.desired_powertrain,
    ...(vehicleIntelligence.buyer_fit || []),
    ...(vehicleIntelligence.feature_highlights || []),
    ...(vehicleIntelligence.selling_points || [])
  ]
    .filter(Boolean)
    .map((part) => String(part).trim())
    .join(" ")
    .toLowerCase();

  const backendBand = String(lead.backend_value_band || "").toUpperCase();
  const financeBand = String(lead.finance_readiness || "").toUpperCase();
  const creditBand = String(lead.estimated_credit_band || "").toUpperCase();
  const backendScore = Number(lead.backend_interest_score || 0);
  const targetMonthly = Number(lead.target_monthly_budget || 0);
  const targetDown = Number(lead.target_down_payment || 0);
  const existingProducts = new Set(normalizeTextList(lead.backend_products_interest).map((item) => item.toLowerCase()));
  const vehicleMatch = Boolean(vehicleIntelligence.catalog_match);
  const buyers = normalizeTextList(vehicleIntelligence.buyer_fit);
  const familyBuyers = buyers.some((item) => /family|commuter|daily|value/.test(item.toLowerCase())) || /family|commuter|daily/.test(corpus);
  const truckOrUtility = /pickup|truck|tacoma|tundra|4runner|suv|awd/.test(corpus);
  const premiumLook = /xse|limited|premium|image|sport/.test(corpus);
  const hybridOrEfficiency = /hybrid|mpg|commuter|efficiency/.test(corpus);
  const paymentSensitive = ["FAIR", "CHALLENGED", "DISCUSSING"].includes(creditBand)
    || targetMonthly > 0 && targetMonthly < 650
    || targetDown > 0 && targetDown < 3000;
  const readinessHigh = ["READY", "PREAPPROVED"].includes(financeBand);

  const scoredProducts = backendProducts.map((product) => {
    let score = product.base_priority || 0;
    const value = product.value;
    if (existingProducts.has(value)) score += 24;
    if (value === "gap" && paymentSensitive) score += 34;
    if (value === "warranty" && (vehicleMatch || familyBuyers || backendScore >= 40)) score += 22;
    if (value === "service_contract" && (vehicleMatch || familyBuyers || readinessHigh)) score += 18;
    if (value === "maintenance" && (familyBuyers || hybridOrEfficiency)) score += 18;
    if (value === "appearance" && (premiumLook || truckOrUtility)) score += 14;
    if (value === "9h_ceramic" && (premiumLook || truckOrUtility || familyBuyers)) score += 18;
    if (value === "tire_wheel" && truckOrUtility) score += 24;
    if (value === "carrx" && (paymentSensitive || /used|trade|confidence|value/.test(corpus))) score += 22;
    if (value === "prepaid_service" && (hybridOrEfficiency || readinessHigh)) score += 16;
    if (backendBand === "VERY_HIGH") score += 8;
    if (backendBand === "HIGH" && ["warranty", "service_contract", "gap"].includes(value)) score += 8;

    const matchingReasons = [];
    if (value === "warranty" && (vehicleMatch || familyBuyers || backendScore >= 40)) matchingReasons.push("Protects the ownership story");
    if (value === "service_contract" && (vehicleMatch || readinessHigh)) matchingReasons.push("Easy next-step protection after the payment is set");
    if (value === "gap" && paymentSensitive) matchingReasons.push("Fits tight payment or low-down situations");
    if (value === "maintenance" && (familyBuyers || hybridOrEfficiency)) matchingReasons.push("Keeps future ownership costs predictable");
    if (value === "appearance" && (premiumLook || truckOrUtility)) matchingReasons.push("Helps preserve the look of the vehicle");
    if (value === "9h_ceramic" && (premiumLook || truckOrUtility || familyBuyers)) matchingReasons.push("Helps protect the finish and keep the vehicle looking newer");
    if (value === "tire_wheel" && truckOrUtility) matchingReasons.push("Good match for SUVs and trucks that will see real road use");
    if (value === "carrx" && (paymentSensitive || /used|trade|confidence|value/.test(corpus))) matchingReasons.push("Adds confidence on used or trade-in inventory");
    if (value === "prepaid_service" && (hybridOrEfficiency || readinessHigh)) matchingReasons.push("Simple ownership story for a buyer who wants convenience");
    if (existingProducts.has(value)) matchingReasons.push("Already showing interest");
    if (!matchingReasons.length) matchingReasons.push(product.script);

    const leadIn = value === "gap"
      ? "Show this early if the customer is focused on keeping the payment comfortable."
      : value === "warranty"
        ? "Lead with this once the customer likes the car and wants protection."
        : value === "tire_wheel"
          ? "Great after you confirm they will actually drive the vehicle a lot."
          : value === "maintenance"
            ? "Use this to simplify future service and ownership cost."
            : value === "prepaid_service"
              ? "Good for buyers who want an easy, bundled ownership story."
              : "Use as a natural add-on after the main deal is established.";

    return {
      ...product,
      priority: score,
      reason: matchingReasons[0],
      script: product.script,
      lead_in: leadIn,
      monthly_impact: formatMonthlyImpactRange(product.monthly_range)
    };
  }).sort((left, right) => right.priority - left.priority);

  const recommendedProducts = scoredProducts.slice(0, 4);
  const topLabels = recommendedProducts.map((item) => item.label);
  const menuGoal = "Present a helpful backend menu on every deal";
  const strategyLabel = paymentSensitive
    ? "Protection-first menu"
    : truckOrUtility
      ? "Utility and protection menu"
      : hybridOrEfficiency
        ? "Efficiency and convenience menu"
        : familyBuyers
          ? "Family protection menu"
          : "Balanced backend menu";
  const strategyReason = paymentSensitive
    ? "The customer still gets the car they want, but the menu should protect the payment and ownership experience."
    : truckOrUtility
      ? "The vehicle and the way they’ll use it give you a natural opening for protection and appearance products."
      : hybridOrEfficiency
        ? "Convenience and future cost control are easy value stories on these deals."
        : "Lead with the most relevant protection story, then make sure they see the rest of the menu options.";
  const openingScript = recommendedProducts.length
    ? `I would open with ${topLabels.slice(0, 2).join(" and ")}${topLabels.length > 2 ? ", then layer in the rest" : ""} because ${strategyReason.toLowerCase()}`
    : "No backend menu recommendation could be built yet.";
  const customerValueTalk = recommendedProducts.length
    ? recommendedProducts.map((item) => `${item.label}: ${item.customer_value || item.reason}`).slice(0, 4)
    : [
        "Start with the vehicle the customer actually wants.",
        "Keep the payment clear and simple.",
        "Only introduce add-ons that solve a real ownership problem."
      ];
  const lowPressureScript = recommendedProducts.length
    ? `If they say they just want the car, keep it simple and direct: "Absolutely. We’ll make sure the car and payment are right first, and then I’m going to show you a few protection options that make ownership easier and can save you money later."`
    : `If they say they just want the car, keep it simple and direct: "Absolutely. We’ll make sure the car and payment are right first, and then I’m going to show you a few protection options that can make ownership easier and protect you later."`;
  const presentationFlow = recommendedProducts.length
    ? [
        {
          title: "Open with the car",
          text: `Start by confirming the ${vehicleIntelligence.catalog_reference?.display_name || lead.vehicle_interest || "vehicle"} and the payment lane so the customer feels heard before you move into the menu.`
        },
        {
          title: "Show the menu",
          text: `Lead with ${recommendedProducts[0].label}${recommendedProducts[1] ? `, then ${recommendedProducts[1].label}` : ""} because those are the cleanest fit for this deal and a good starting point for the rest of the menu.`
        },
        {
          title: "Close with choice",
          text: "Use simple ownership language, show the value, and make sure they have a fair chance to choose the coverage that helps them most."
        }
      ]
    : [
        {
          title: "Open with the car",
          text: "Confirm the vehicle and the monthly payment first."
        },
        {
          title: "Offer one helpful protection",
          text: "Introduce the products that solve a real ownership problem and make the deal better for the customer."
        },
        {
          title: "Keep the decision easy",
          text: "Stay value-first and keep guiding them through the options until the menu is complete."
        }
      ];
  const objectionResponse = paymentSensitive
    ? "If they push on payment, keep the conversation on GAP and maintenance first because those protect the deal without making the menu feel excessive."
    : "If they hesitate, explain how the protection helps them keep the vehicle and ownership experience simple.";
  const nextStep = recommendedProducts.length
    ? `Show the payment, then present ${topLabels.slice(0, 3).join(", ")} before you wrap the deal.`
    : "Use the payment desk and vehicle profile before presenting a menu.";
  const estimatedLiftMin = recommendedProducts.reduce((sum, item) => sum + Number(item.monthly_range?.[0] || 0), 0);
  const estimatedLiftMax = recommendedProducts.reduce((sum, item) => sum + Number(item.monthly_range?.[1] || 0), 0);

  return {
    strategy_label: strategyLabel,
    strategy_reason: strategyReason,
    menu_goal: menuGoal,
    opening_script: openingScript,
    customer_value_talk: customerValueTalk,
    low_pressure_script: lowPressureScript,
    presentation_flow: presentationFlow,
    objection_response: objectionResponse,
    next_step: nextStep,
    estimated_lift: `${formatUsd(estimatedLiftMin)}-${formatUsd(estimatedLiftMax)} / mo est.`,
    recommended_products: recommendedProducts,
    menu_order: scoredProducts,
    signals: {
      payment_sensitive: paymentSensitive,
      family_buyers: familyBuyers,
      truck_or_utility: truckOrUtility,
      premium_look: premiumLook,
      hybrid_or_efficiency: hybridOrEfficiency,
      backend_score: backendScore,
      finance_readiness: financeBand,
      credit_band: creditBand
    }
  };
}

function syncPaymentDraftFromDom() {
  appState.paymentDraft = getCurrentPaymentDraft();
}

function formatClock(value = new Date()) {
  try {
    return new Date(value).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  } catch {
    return "";
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function summarizeText(value, maxLength = 180) {
  const text = String(value ?? "").trim();
  if (!text) return "";
  if (text.length <= maxLength) return text;
  return `${text.slice(0, maxLength - 1).trimEnd()}...`;
}

function titleCaseWords(value = "") {
  return String(value)
    .replaceAll("_", " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(" ");
}

function formatHumanStatus(value = "", fallback = "-") {
  const raw = String(value ?? "").trim();
  if (!raw) return fallback;
  const normalized = raw.toUpperCase();
  const labels = {
    NONE: "None",
    NEW: "New",
    ENGAGED: "Engaged",
    QUALIFIED: "Qualified",
    APPOINTMENT_SET: "Appointment set",
    SHOWED: "Showed",
    CLOSED_WON: "Sold",
    CLOSED_LOST: "Closed lost",
    DO_NOT_CONTACT: "Do not contact",
    OPEN: "Open",
    DONE: "Done",
    PENDING: "Pending review",
    APPROVED: "Approved",
    REJECTED: "Rejected",
    HELD: "On hold",
    PASSED: "Passed",
    BLOCKED: "Blocked",
    NOT_RUN: "Pending safety check",
    SUCCESS: "Healthy",
    ERROR: "Needs attention",
    FAILED: "Failed",
    RUNNING: "Running",
    WAITING: "Waiting"
  };
  return labels[normalized] || titleCaseWords(raw);
}

function cleanDisplayText(value, options = {}) {
  let text = String(value ?? "");
  const replacements = [
    ["â€™", "'"],
    ["â€œ", '"'],
    ["â€", '"'],
    ["â€“", "-"],
    ["â€”", "-"],
    ["â€¦", "..."],
    ["Â", ""]
  ];
  replacements.forEach(([from, to]) => {
    text = text.replaceAll(from, to);
  });
  if (options.leadName) {
    text = text.replaceAll("[Customer Name]", options.leadName);
  }
  if (options.userName) {
    text = text.replaceAll("[Your Name]", options.userName);
  }
  return text.trim();
}

function summarizeActionResult(result) {
  if (!result) return "";
  if (result.error) return `Something needs attention: ${result.error}`;
  if (result.status === "updated" && result.lead?.preferred_language) {
    return `Language preference saved as ${formatHumanStatus(result.lead.preferred_language, "English")}.`;
  }
  if (result.status === "updated" && result.lead?.routeone_stage) {
    return `RouteOne stage saved as ${formatHumanStatus(result.lead.routeone_stage, "Not started")}.`;
  }
  if (result.status === "updated" && result.lead?.jacket_status) {
    return `Deal jacket saved as ${formatHumanStatus(result.lead.jacket_status, "Needs prep")}.`;
  }
  if (result.status === "updated" && result.lead) {
    return "Lead details were saved successfully.";
  }
  if (result.status === "existing" && result.queue_item?.id) {
    return "That same draft is already waiting in the approval queue.";
  }
  if (result.status === "queued" || result.queue_id) {
    return `Draft queued for review${result.queue_id ? ` (${result.queue_id.slice(0, 8)})` : ""}.`;
  }
  if (result.status === "sent") {
    return "Message sent successfully.";
  }
  if (result.status === "ok") {
    return "Toyota OS completed that request successfully.";
  }
  return "";
}

function summarizeBackendProfileResult(result) {
  if (!result) return "No backend profile update has been saved for this lead yet.";
  if (result.error) return `Backend profile save failed: ${result.error}`;
  const lead = result.lead || {};
  const products = Array.isArray(lead.backend_products_interest) ? lead.backend_products_interest.map((item) => titleCaseWords(item)).join(", ") : "";
  const details = [
    lead.backend_interest_score !== undefined ? `score ${lead.backend_interest_score}` : "",
    lead.backend_value_band ? formatHumanStatus(lead.backend_value_band) : "",
    lead.finance_readiness ? formatHumanStatus(lead.finance_readiness) : "",
    products ? `products: ${products}` : ""
  ].filter(Boolean);
  return details.length ? `Backend profile saved: ${details.join(" · ")}.` : "Backend profile saved.";
}

function summarizeDealProfileResult(result) {
  if (!result) return "No deal economics update has been saved for this lead yet.";
  if (result.error) return `Deal economics save failed: ${result.error}`;
  const lead = result.lead || {};
  const details = [
    Number(lead.front_gross || 0) > 0 ? `front ${formatUsd(lead.front_gross)}` : "",
    Number(lead.backend_gross || 0) > 0 ? `backend ${formatUsd(lead.backend_gross)}` : "",
    Number(lead.net_profit || 0) > 0 ? `net ${formatUsd(lead.net_profit)}` : "",
    lead.still_name ? `${lead.still_name}${Number(lead.still_bonus_amount || 0) > 0 ? ` (${formatUsd(lead.still_bonus_amount)})` : ""}` : ""
  ].filter(Boolean);
  return details.length ? `Deal economics saved: ${details.join(" · ")}.` : "Deal economics saved.";
}

function summarizeLeadEmailResult(result) {
  if (!result) return "No email draft has been created for this lead yet.";
  if (result.error) return `Email draft creation failed: ${result.error}`;
  const queueItem = result.queue_item || result.queue || {};
  if (result.status === "existing") {
    return "That email draft is already waiting in the approval queue.";
  }
  if (queueItem.id || result.queue_id) {
    return `Email draft queued for review${(queueItem.id || result.queue_id) ? ` (${String(queueItem.id || result.queue_id).slice(0, 8)})` : ""}.`;
  }
  return summarizeActionResult(result) || "Email draft created.";
}

function summarizeCallDraftResult(result) {
  if (!result) return "Queue the current call script into the approval flow when you are ready.";
  if (result.error) return `Call script queue failed: ${result.error}`;
  const queueItem = result.queue_item || result.queue || {};
  const channelLabel = String(result.channel || "sms").toUpperCase();
  if (result.status === "existing") {
    return `That ${channelLabel} follow-up draft is already waiting in the approval queue.`;
  }
  if (queueItem.id || result.queue_id) {
    return `Call script queued as a ${channelLabel} draft${(queueItem.id || result.queue_id) ? ` (${String(queueItem.id || result.queue_id).slice(0, 8)})` : ""}.`;
  }
  return summarizeActionResult(result) || "Call script queued for approval.";
}

function summarizeCallOutcomeResult(result) {
  if (!result) return "Call outcome guidance will show here after you save it.";
  if (result.error) return `Call outcome save failed: ${result.error}`;
  const outcome = result.call_outcome || result.latest_outcome || result.outcome || "";
  const nextAction = result.next_action || result.lead?.next_action || result.call_intelligence?.next_action || "";
  const note = result.notes || result.latest_outcome_notes || "";
  const parts = [
    outcome ? `Outcome saved as ${formatHumanStatus(outcome)}.` : "",
    nextAction ? `Next move: ${nextAction}` : "",
    note ? `Note: ${note}` : ""
  ].filter(Boolean);
  return parts.join(" ") || "Call outcome saved.";
}

function summarizeCalendarResult(result) {
  if (!result) return "No calendar export or Google sync has run yet.";
  if (result.error) return `Calendar action failed: ${result.error}`;
  if (result.status === "skipped") return result.message || "Calendar sync was skipped safely.";
  if (result.status === "exported") {
    return `${result.event_count || 0} calendar events exported to the local .ics file.`;
  }
  if (result.status === "ok" || result.status === "synced") {
    return result.message || `${result.event_count || result.created || 0} calendar items were processed successfully.`;
  }
  return summarizeActionResult(result) || "Calendar action completed.";
}

function summarizeAdapterMapping(mapped = {}) {
  const lines = [];
  if (mapped.full_name) lines.push(`Lead: ${mapped.full_name}`);
  if (mapped.phone || mapped.email) lines.push(`Contact: ${[mapped.phone, mapped.email].filter(Boolean).join(" · ")}`);
  if (mapped.vehicle_interest) lines.push(`Vehicle: ${mapped.vehicle_interest}`);
  if (mapped.source || mapped.source_system) lines.push(`Source: ${mapped.source || mapped.source_system}`);
  if (mapped.source_record_id) lines.push(`CRM record: ${mapped.source_record_id}`);
  return lines.join("\n") || "Toyota OS could not map that payload into a clean lead preview.";
}

function summarizeAdapterDelivery(result) {
  if (!result) return "No DriveCentric payload has been sent into Toyota intake yet.";
  if (result.error) return `Delivery failed: ${result.error}`;
  const parts = [];
  if (result.status) parts.push(formatHumanStatus(result.status));
  if (result.lead_id) parts.push(`lead ${String(result.lead_id).slice(0, 8)}`);
  if (result.queue_id) parts.push(`queue ${String(result.queue_id).slice(0, 8)}`);
  return parts.length ? `DriveCentric delivery: ${parts.join(" · ")}.` : "DriveCentric delivery completed.";
}

function summarizeEmailResult(result) {
  if (!result) return "No Resend test email has been sent yet.";
  if (result.error) return `Email send failed: ${result.error}`;
  const recipient = result.to || result.email || result.recipient || "";
  const id = result.id || result.email_id || "";
  if (recipient || id) {
    return `Test email sent${recipient ? ` to ${recipient}` : ""}${id ? ` · ID ${String(id).slice(0, 12)}` : ""}.`;
  }
  return summarizeActionResult(result) || "Test email sent.";
}

function buildFinanceChecklist(lead = {}, detail = {}) {
  const queue = detail?.queue || [];
  const paymentReady = Number(lead.target_monthly_budget || 0) > 0 || Number(lead.target_down_payment || 0) > 0 || Number(lead.payment_term_months || 0) > 0;
  const hasBackend = Number(lead.backend_interest_score || 0) > 0 || (Array.isArray(lead.backend_products_interest) && lead.backend_products_interest.length > 0);
  const hasContact = Boolean((lead.phone || "").trim() || (lead.email || "").trim());
  const hasVehicle = Boolean((lead.vehicle_interest || lead.desired_model || "").trim());
  const hasLanguage = Boolean((lead.preferred_language || "").trim());
  const hasApproval = queue.some((item) => (item.approval_status || "").toUpperCase() === "PENDING" || (item.approval_status || "").toUpperCase() === "APPROVED");
  const hasDealEconomics = Number(lead.front_gross || 0) > 0 || Number(lead.backend_gross || 0) > 0 || Number(lead.net_profit || 0) > 0;
  const hasFinanceReadiness = Boolean((lead.finance_readiness || "").trim() && (lead.finance_readiness || "").toUpperCase() !== "UNKNOWN");

  const checklist = [
    {
      label: "Customer contact",
      status: hasContact ? "complete" : "pending",
      text: hasContact ? "Phone or email is on file." : "Add at least one working contact method."
    },
    {
      label: "Vehicle identified",
      status: hasVehicle ? "complete" : "pending",
      text: hasVehicle ? "Toyota OS matched a vehicle or model." : "Confirm the vehicle before structuring the deal."
    },
    {
      label: "Payment target",
      status: paymentReady ? "complete" : "pending",
      text: paymentReady ? "Payment target or term is set." : "Capture budget, term, or down payment."
    },
    {
      label: "Backend profile",
      status: hasBackend ? "complete" : "pending",
      text: hasBackend ? "Warranty or add-on interest is logged." : "Capture add-on appetite before the menu."
    },
    {
      label: "Language",
      status: hasLanguage ? "complete" : "pending",
      text: hasLanguage ? `Customer language is set to ${formatHumanStatus(lead.preferred_language, "English")}.` : "Set the customer language before sending."
    },
    {
      label: "Finance readiness",
      status: hasFinanceReadiness ? "complete" : "pending",
      text: hasFinanceReadiness ? `Marked ${formatHumanStatus(lead.finance_readiness, "Unknown")}.` : "Mark the finance lane once the profile is clear."
    },
    {
      label: "Approval queue",
      status: hasApproval ? "complete" : "pending",
      text: hasApproval ? "A draft or approval item is already in flight." : "Create the first-touch or follow-up draft."
    },
    {
      label: "Deal economics",
      status: hasDealEconomics ? "complete" : "pending",
      text: hasDealEconomics ? "Gross and stills are being tracked." : "Add gross, net, and stills after the deal pencils."
    }
  ];

  const completed = checklist.filter((item) => item.status === "complete").length;
  return {
    checklist,
    completed,
    total: checklist.length,
    readiness_percent: Math.round((completed / checklist.length) * 100),
    routeone_stage: hasFinanceReadiness ? formatHumanStatus(lead.finance_readiness, "Unknown") : "Not started",
    routeone_note: hasFinanceReadiness
      ? "RouteOne prep should start from this finance lane."
      : "Use Toyota OS to set the lane before launching RouteOne.",
    jacket_status: hasDealEconomics && hasApproval ? "Ready to review" : "Needs prep",
    payment_status: paymentReady ? "Structured" : "Not structured"
  };
}

function buildFinanceDeskModel() {
  const selected = appState.leadDetail?.lead?.id === appState.selectedLeadId
    ? appState.leadDetail.lead
    : appState.leads.find((lead) => lead.id === appState.selectedLeadId) || appState.leadDetail?.lead || appState.leads[0] || {};
  const selectedDetail = appState.leadDetail?.lead?.id === selected.id
    ? appState.leadDetail
    : (selected.id ? { lead: selected, queue: [], activity: [] } : { lead: {}, queue: [], activity: [] });
  const financeLeads = [...appState.leads]
    .sort((left, right) => financePriorityScore(right) - financePriorityScore(left))
    .slice(0, 8);
  const financeReadyLeads = appState.leads.filter((lead) => ["READY", "PREAPPROVED"].includes((lead.finance_readiness || "").toUpperCase()));
  const backendStrongLeads = appState.leads.filter((lead) => Number(lead.backend_interest_score || 0) >= 50 || ["HIGH", "VERY_HIGH"].includes((lead.backend_value_band || "").toUpperCase()));
  const jacketReadyLeads = appState.leads.filter((lead) => Number(lead.target_monthly_budget || 0) > 0 && (lead.phone || lead.email));
  const checklist = buildFinanceChecklist(selected, selectedDetail);
  const paymentDraft = buildPaymentDraft(selected, selectedDetail?.vehicle_intelligence || {});
  const paymentQuote = appState.paymentQuoteResult?.quote || null;
  return {
    selected,
    financeLeads,
    financeReadyLeads,
    backendStrongLeads,
    jacketReadyLeads,
    checklist,
    paymentDraft,
    paymentQuote,
    summaryCards: [
      {
        tone: "warm",
        label: "Priority deal",
        title: financeLeads[0]?.full_name || selected.full_name || "No lead selected",
        text: financeLeads[0]
          ? `${financeLeads[0].vehicle_interest || "Vehicle pending"} · ${formatHumanStatus(financeLeads[0].finance_readiness || "UNKNOWN", "Unknown")} · backend ${financeLeads[0].backend_interest_score ?? 0}`
          : "No finance-ready lead is selected yet."
      },
      {
        tone: "calm",
        label: "Finance ready",
        title: `${financeReadyLeads.length} leads`,
        text: "Customers already marked ready or preapproved."
      },
      {
        tone: "ink",
        label: "Backend upside",
        title: `${backendStrongLeads.length} leads`,
        text: "Leads with strong add-on or product potential."
      },
      {
        tone: "gold",
        label: "Jacket readiness",
        title: `${checklist.readiness_percent}% ready`,
        text: `${jacketReadyLeads.length} leads already have budget and contact info captured.`
      }
    ],
    selectedSummary: [
      ["Vehicle", selected.vehicle_interest || selected.desired_model || "-"],
      ["Finance lane", formatHumanStatus(selected.finance_readiness, "Unknown")],
      ["Payment target", selected.target_monthly_budget ? formatUsd(selected.target_monthly_budget) : "-"],
      ["Down payment", selected.target_down_payment ? formatUsd(selected.target_down_payment) : "-"],
      ["APR", selected.estimated_apr ? `${selected.estimated_apr}%` : "-"],
      ["Credit band", formatHumanStatus(selected.estimated_credit_band, "Unknown")],
      ["Backend score", selected.backend_interest_score ?? "-"],
      ["Backend band", formatHumanStatus(selected.backend_value_band, "Unknown")]
    ],
    routeoneSummary: [
      ["Stage", checklist.routeone_stage],
      ["Status", checklist.jacket_status],
      ["Note", checklist.routeone_note]
    ],
    paymentSummary: paymentQuote ? [
      ["Monthly", formatUsd(paymentQuote.monthly_payment)],
      ["Amount financed", formatUsd(paymentQuote.amount_financed)],
      ["APR", `${paymentQuote.apr}%`],
      ["Term", `${paymentQuote.term_months} months`]
    ] : [
      ["Monthly", selected.target_monthly_budget ? formatUsd(selected.target_monthly_budget) : "-"],
      ["Down", selected.target_down_payment ? formatUsd(selected.target_down_payment) : "-"],
      ["Term", selected.payment_term_months ? `${selected.payment_term_months} months` : "-"],
      ["APR", selected.estimated_apr ? `${selected.estimated_apr}%` : "-"]
    ]
  };
}

function renderFinanceDesk() {
  const finance = buildFinanceDeskModel();
  appState.financeDesk = finance;
  byId("finance-hero-strip").innerHTML = finance.summaryCards.map((card) => `
    <article class="metric-panel ${card.tone === "warm" ? "primary" : ""}">
      <p class="section-label">${escapeHtml(card.label)}</p>
      <strong>${escapeHtml(card.title)}</strong>
      <span>${escapeHtml(card.text)}</span>
    </article>
  `).join("");

  byId("finance-priority-list").innerHTML = finance.financeLeads.map((lead) => `
    <button class="list-card finance-lead-row ${appState.selectedLeadId === lead.id ? "selected" : ""}" data-id="${lead.id}">
      <div class="list-card-top">
        <div>
          <p class="section-label">${escapeHtml(lead.full_name || "Unknown lead")}</p>
          <h4>${escapeHtml(lead.vehicle_interest || lead.desired_model || "Vehicle pending")}</h4>
        </div>
        <span class="pill ${["READY", "PREAPPROVED"].includes((lead.finance_readiness || "").toUpperCase()) ? "success" : "pending"}">${escapeHtml(formatHumanStatus(lead.finance_readiness, "Unknown"))}</span>
      </div>
      <p class="list-meta">Payment ${escapeHtml(lead.target_monthly_budget ? formatUsd(lead.target_monthly_budget) : "unset")} · Backend ${escapeHtml(String(lead.backend_interest_score ?? 0))} · Focus ${escapeHtml(String(Math.round(financePriorityScore(lead))))}</p>
      <p class="list-meta">${escapeHtml(lead.next_action || "No next action set yet.")}</p>
    </button>
  `).join("") || `<div class="empty-state">No finance leads available yet.</div>`;

  byId("finance-selected-name").textContent = finance.selected.full_name || "Select a lead";
  byId("finance-selected-pill").textContent = finance.selected.id ? formatHumanStatus(finance.selected.finance_readiness, "Unknown") : "Ready";
  byId("finance-selected-grid").innerHTML = finance.selectedSummary.map(([label, value]) => `
    <div class="detail-row">
      <label>${escapeHtml(label)}</label>
      <div>${escapeHtml(value || "-")}</div>
    </div>
  `).join("");

  byId("finance-next-actions").innerHTML = [
    finance.selected.next_action ? `Next action: ${finance.selected.next_action}` : "No next action is set.",
    finance.selected.backend_notes ? `Backend notes: ${finance.selected.backend_notes}` : "No backend notes captured yet.",
    finance.selected.ai_summary ? `AI summary: ${finance.selected.ai_summary}` : "No AI summary is available yet."
  ].map((text) => `<div class="activity-item"><p>${escapeHtml(text)}</p></div>`).join("");

  byId("finance-checklist").innerHTML = finance.checklist.checklist.map((item) => `
    <div class="checklist-item">
      <div>
        <strong>${escapeHtml(item.label)}</strong>
        <p>${escapeHtml(item.text)}</p>
      </div>
      <span class="checklist-status ${item.status}">${item.status === "complete" ? "Complete" : "Pending"}</span>
    </div>
  `).join("");

  byId("finance-routeone-grid").innerHTML = finance.routeoneSummary.map(([label, value]) => `
    <div class="detail-row">
      <label>${escapeHtml(label)}</label>
      <div>${escapeHtml(value)}</div>
    </div>
  `).join("");

  byId("finance-payment-grid").innerHTML = finance.paymentSummary.map(([label, value]) => `
    <div class="detail-row">
      <label>${escapeHtml(label)}</label>
      <div>${escapeHtml(value)}</div>
    </div>
  `).join("");

  byId("finance-payment-result").textContent = finance.paymentQuote
    ? describePaymentQuoteResult({ quote: finance.paymentQuote })
    : "Finance Desk will use the payment profile above to build a quote when you run one from Lead Detail.";

  document.querySelectorAll(".finance-lead-row").forEach((button) => {
    button.addEventListener("click", async () => {
      appState.selectedLeadId = button.dataset.id;
      await loadLeadDetail(button.dataset.id);
      renderLeads();
      switchScreen("leads");
    });
  });
}

const routeoneStageOptions = [
  ["NOT_STARTED", "Not started"],
  ["APPLICATION_STARTED", "Application started"],
  ["BUREAU_PULLED", "Bureau pulled"],
  ["OFAC_CLEARED", "OFAC cleared"],
  ["ID_VERIFIED", "ID verified"],
  ["SUBMITTED_TO_LENDERS", "Submitted to lenders"],
  ["APPROVED", "Approved"],
  ["CONDITIONAL", "Conditional"],
  ["STIPS_REQUESTED", "Stips requested"],
  ["CONTRACTING_READY", "Contracting ready"],
  ["FUNDED_PENDING", "Funded pending"],
  ["FUNDED_COMPLETE", "Funded complete"],
  ["DECLINED", "Declined"]
];

const dealJacketStatusOptions = [
  ["NEEDS_PREP", "Needs prep"],
  ["READY_TO_PRINT", "Ready to print"],
  ["PRINTING", "Printing"],
  ["READY_TO_UPLOAD", "Ready to upload"],
  ["WAITING_ON_STIPS", "Waiting on stips"],
  ["DELIVERY_READY", "Delivery ready"],
  ["DELIVERED", "Delivered"]
];

const routeoneChecklistItems = [
  ["Credit disclosure", "Customer has the credit disclosure ready to print and sign."],
  ["OFAC", "OFAC result has been checked and logged."],
  ["ID verification", "Customer identity is verified and ready for the deal jacket."],
  ["Stips", "Missing stipulations are listed and assigned."],
  ["Lender submit", "Application has been submitted to the right lender lane."],
  ["Contracting", "Contracting is ready or already complete."],
  ["Funding", "Funding is complete or the file is waiting on final release."]
];

const jacketChecklistItems = [
  ["Credit disclosure", "Credit disclosure is printed, signed, and stored."],
  ["OFAC result", "OFAC proof is filed in the jacket."],
  ["ID verification", "Driver's license or identity proof is in the deal."],
  ["Proof of residence", "Residence proof is included."],
  ["Proof of income", "Income proof is included if required."],
  ["Insurance card", "Insurance has been confirmed."],
  ["Buyer’s order", "Buyer's order is signed."],
  ["Stip sheet", "Lender stip sheet is attached."],
  ["Privacy disclosure", "Privacy disclosure is signed."],
  ["Menu docs", "Menu acceptance or decline docs are filed."],
  ["Registration", "Registration documents are included."],
  ["Payoff docs", "Trade payoff docs are included when needed."]
];

function normalizeTextList(value) {
  if (Array.isArray(value)) {
    return value.map((item) => cleanDisplayText(String(item || "").trim())).filter(Boolean);
  }
  if (!value) return [];
  return String(value)
    .split(/[\n,]+/)
    .map((item) => cleanDisplayText(item.trim()))
    .filter(Boolean);
}

function normalizeKeyText(value) {
  return cleanDisplayText(value).toLowerCase().replace(/[^a-z0-9]+/g, "");
}

function joinTextList(value) {
  return normalizeTextList(value).join("\n");
}

function routeoneStageRank(stage = "") {
  const normalized = String(stage || "").trim().toUpperCase();
  const order = {
    NOT_STARTED: 0,
    APPLICATION_STARTED: 1,
    BUREAU_PULLED: 2,
    OFAC_CLEARED: 3,
    ID_VERIFIED: 4,
    SUBMITTED_TO_LENDERS: 5,
    APPROVED: 6,
    CONDITIONAL: 7,
    STIPS_REQUESTED: 8,
    CONTRACTING_READY: 9,
    FUNDED_PENDING: 10,
    FUNDED_COMPLETE: 11,
    DECLINED: 12
  };
  return order[normalized] ?? 0;
}

function routeonePriorityScore(lead = {}) {
  const financeBase = financePriorityScore(lead);
  const stage = routeoneStageRank(lead.routeone_stage || lead.finance_readiness);
  const missingStips = normalizeTextList(lead.routeone_missing_stips).length;
  const statusPenalty = ["CLOSED_WON", "CLOSED_LOST", "DO_NOT_CONTACT"].includes(String(lead.status || "").toUpperCase()) ? -60 : 0;
  return financeBase + (stage * 10) + (missingStips * 7) + statusPenalty;
}

function buildRouteoneChecklist(lead = {}) {
  const stageRank = routeoneStageRank(lead.routeone_stage || lead.finance_readiness);
  const missingStips = normalizeTextList(lead.routeone_missing_stips);
  const hasContact = Boolean(lead.phone || lead.email);
  const hasVehicle = Boolean(lead.vehicle_interest || lead.desired_model);
  const items = routeoneChecklistItems.map(([label, text]) => {
    let complete = false;
    switch (label) {
      case "Credit disclosure":
        complete = stageRank >= 1 || lead.finance_readiness === "READY" || lead.finance_readiness === "PREAPPROVED";
        break;
      case "OFAC":
        complete = stageRank >= 3;
        break;
      case "ID verification":
        complete = stageRank >= 4;
        break;
      case "Stips":
        complete = stageRank >= 5 || missingStips.length === 0;
        break;
      case "Lender submit":
        complete = stageRank >= 5;
        break;
      case "Contracting":
        complete = stageRank >= 9;
        break;
      case "Funding":
        complete = stageRank >= 10 || ["FUNDED_PENDING", "FUNDED_COMPLETE"].includes(String(lead.routeone_stage || "").toUpperCase());
        break;
      default:
        complete = false;
    }
    return {
      label,
      text,
      status: complete ? "complete" : "pending"
    };
  });

  return {
    items,
    readiness_percent: Math.round((items.filter((item) => item.status === "complete").length / items.length) * 100),
    missing_stips: missingStips,
    stage: formatHumanStatus(lead.routeone_stage || lead.finance_readiness, "Not started"),
    next_action: lead.routeone_next_action || lead.next_action || "No RouteOne next action is set.",
    notes: lead.routeone_notes || "No RouteOne notes captured yet.",
    compliance_summary: hasContact && hasVehicle
      ? "Contact and vehicle are captured; finish the lane with stips and lender steps."
      : "Capture the customer, the vehicle, and the finance lane before you move into RouteOne.",
    missing_contact: !hasContact,
    missing_vehicle: !hasVehicle
  };
}

function buildRouteoneBoardModel() {
  const selected = appState.leadDetail?.lead?.id === appState.selectedLeadId
    ? appState.leadDetail.lead
    : appState.leads.find((lead) => lead.id === appState.selectedLeadId) || appState.leadDetail?.lead || appState.leads[0] || {};
  const routeoneLeads = [...appState.leads]
    .sort((left, right) => routeonePriorityScore(right) - routeonePriorityScore(left))
    .slice(0, 8);
  const selectedChecklist = buildRouteoneChecklist(selected);
  const routeoneFiles = appState.leads.filter((lead) => routeoneStageRank(lead.routeone_stage || lead.finance_readiness) > 0);
  const stipsOutstanding = appState.leads.reduce((sum, lead) => sum + normalizeTextList(lead.routeone_missing_stips).length, 0);
  const contractingReady = appState.leads.filter((lead) => routeoneStageRank(lead.routeone_stage) >= 9).length;
  const fundedDeals = appState.leads.filter((lead) => routeoneStageRank(lead.routeone_stage) >= 10 || ["CLOSED_WON"].includes(String(lead.status || "").toUpperCase())).length;
  return {
    selected,
    routeoneLeads,
    selectedChecklist,
    summaryCards: [
      {
        tone: "warm",
        label: "Active files",
        title: `${routeoneFiles.length} deals`,
        text: "RouteOne progress is being tracked without surfacing raw bureau or OFAC details."
      },
      {
        tone: "calm",
        label: "Stip work",
        title: `${stipsOutstanding} items`,
        text: "Missing stipulations that still need to be collected, printed, or confirmed."
      },
      {
        tone: "ink",
        label: "Contracting ready",
        title: `${contractingReady} files`,
        text: "Deals that are close to or ready for the contracting step."
      },
      {
        tone: "gold",
        label: "Funded",
        title: `${fundedDeals} deals`,
        text: "Files that are fully funded or already converted to sold deals."
      }
    ]
  };
}

function renderRouteoneBoard() {
  const routeone = buildRouteoneBoardModel();
  appState.routeoneBoard = routeone;
  byId("routeone-hero-strip").innerHTML = routeone.summaryCards.map((card) => `
    <article class="metric-panel ${card.tone === "warm" ? "primary" : ""}">
      <p class="section-label">${escapeHtml(card.label)}</p>
      <strong>${escapeHtml(card.title)}</strong>
      <span>${escapeHtml(card.text)}</span>
    </article>
  `).join("");

  byId("routeone-priority-list").innerHTML = routeone.routeoneLeads.map((lead) => `
    <button class="list-card finance-lead-row routeone-lead-row ${appState.selectedLeadId === lead.id ? "selected" : ""}" data-id="${lead.id}">
      <div class="list-card-top">
        <div>
          <p class="section-label">${escapeHtml(lead.full_name || "Unknown lead")}</p>
          <h4>${escapeHtml(lead.vehicle_interest || lead.desired_model || "Vehicle pending")}</h4>
        </div>
        <span class="pill ${routeoneStageRank(lead.routeone_stage || lead.finance_readiness) >= 9 ? "success" : "pending"}">${escapeHtml(formatHumanStatus(lead.routeone_stage || lead.finance_readiness, "Not started"))}</span>
      </div>
      <p class="list-meta">Stips ${escapeHtml(String(normalizeTextList(lead.routeone_missing_stips).length))} · Credit ${escapeHtml(formatHumanStatus(lead.estimated_credit_band, "Unknown"))} · Focus ${escapeHtml(String(Math.round(routeonePriorityScore(lead))))}</p>
      <p class="list-meta">${escapeHtml(lead.routeone_next_action || lead.next_action || "No RouteOne action set yet.")}</p>
    </button>
  `).join("") || `<div class="empty-state">No RouteOne files are ready yet.</div>`;

  byId("routeone-selected-name").textContent = routeone.selected.full_name || "Select a lead";
  byId("routeone-selected-pill").textContent = routeone.selected.id ? formatHumanStatus(routeone.selected.routeone_stage || routeone.selected.finance_readiness, "Not started") : "Ready";
  byId("routeone-selected-grid").innerHTML = [
    ["Stage", routeone.selectedChecklist.stage],
    ["Readiness", `${routeone.selectedChecklist.readiness_percent}%`],
    ["Missing stips", routeone.selectedChecklist.missing_stips.length ? routeone.selectedChecklist.missing_stips.join(", ") : "None"],
    ["Finance readiness", formatHumanStatus(routeone.selected.finance_readiness, "Unknown")],
    ["Credit band", formatHumanStatus(routeone.selected.estimated_credit_band, "Unknown")],
    ["Next action", routeone.selectedChecklist.next_action],
    ["Last updated", formatTimestamp(routeone.selected.routeone_last_updated_at || routeone.selected.updated_at)]
  ].map(([label, value]) => `
    <div class="detail-row">
      <label>${escapeHtml(label)}</label>
      <div>${escapeHtml(value)}</div>
    </div>
  `).join("");

  byId("routeone-next-actions").innerHTML = [
    routeone.selectedChecklist.compliance_summary,
    routeone.selectedChecklist.notes,
    routeone.selectedChecklist.next_action
  ].map((text) => `<div class="activity-item"><p>${escapeHtml(text)}</p></div>`).join("");

  byId("routeone-checklist").innerHTML = routeone.selectedChecklist.items.map((item) => `
    <div class="checklist-item">
      <div>
        <strong>${escapeHtml(item.label)}</strong>
        <p>${escapeHtml(item.text)}</p>
      </div>
      <span class="checklist-status ${item.status}">${item.status === "complete" ? "Complete" : "Pending"}</span>
    </div>
  `).join("");

  const selectedLead = routeone.selected || {};
  byId("routeone-stage-select").innerHTML = routeoneStageOptions.map(([value, label]) => `
    <option value="${value}" ${(String(selectedLead.routeone_stage || selectedLead.finance_readiness || "NOT_STARTED").toUpperCase() === value) ? "selected" : ""}>${label}</option>
  `).join("");
  byId("routeone-missing-stips-input").value = joinTextList(selectedLead.routeone_missing_stips);
  byId("routeone-next-action-input").value = selectedLead.routeone_next_action || selectedLead.next_action || "";
  byId("routeone-notes-input").value = selectedLead.routeone_notes || "";
  byId("routeone-save-button").disabled = !selectedLead.id;
  byId("routeone-status-result").textContent = summarizeActionResult(appState.routeoneResult) || "RouteOne progress will show here after you save changes.";

  document.querySelectorAll(".routeone-lead-row").forEach((button) => {
    button.addEventListener("click", async () => {
      appState.selectedLeadId = button.dataset.id;
      await loadLeadDetail(button.dataset.id);
      renderLeads();
      switchScreen("routeone-board");
    });
  });

  byId("routeone-save-button").onclick = async () => {
    if (!selectedLead.id) return;
    const payload = {
      routeone_stage: byId("routeone-stage-select").value,
      routeone_missing_stips: normalizeTextList(byId("routeone-missing-stips-input").value),
      routeone_next_action: byId("routeone-next-action-input").value,
      routeone_notes: byId("routeone-notes-input").value
    };
    appState.routeoneResult = await fetchJson(`/api/leads/${selectedLead.id}/routeone-status`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    await loadLeadDetail(selectedLead.id);
    renderLeads();
    renderRouteoneBoard();
    switchScreen("routeone-board");
  };
}

function buildDealJacketChecklist(lead = {}) {
  const missingItems = normalizeTextList(lead.jacket_missing_items);
  const missingSet = new Set(missingItems.map((item) => normalizeKeyText(item)));
  const items = jacketChecklistItems.map(([label, text]) => {
    const key = normalizeKeyText(label);
    const complete = !missingSet.has(key);
    return {
      label,
      text,
      status: complete ? "complete" : "pending"
    };
  });
  const printQueue = normalizeTextList(lead.jacket_print_queue);
  const uploadQueue = normalizeTextList(lead.jacket_upload_queue);
  return {
    items,
    readiness_percent: Math.round((items.filter((item) => item.status === "complete").length / items.length) * 100),
    missing_items: missingItems,
    print_queue: printQueue,
    upload_queue: uploadQueue,
    jacket_status: formatHumanStatus(lead.jacket_status, "Needs prep"),
    delivery_status: formatHumanStatus(lead.delivery_status, "Not set"),
    notes: lead.jacket_notes || "No deal jacket notes captured yet.",
    next_action: lead.jacket_next_action || lead.next_action || "No deal jacket next action is set."
  };
}

function buildDealJacketModel() {
  const selected = appState.leadDetail?.lead?.id === appState.selectedLeadId
    ? appState.leadDetail.lead
    : appState.leads.find((lead) => lead.id === appState.selectedLeadId) || appState.leadDetail?.lead || appState.leads[0] || {};
  const selectedDetail = appState.leadDetail?.lead?.id === selected.id ? appState.leadDetail : { lead: selected, queue: [], activity: [] };
  const jacketLeads = [...appState.leads]
    .sort((left, right) => {
      const rightScore = (right.sold_at ? 100 : 0) + (normalizeTextList(right.jacket_missing_items).length * 5) + (normalizeTextList(right.jacket_print_queue).length * 3) + (normalizeTextList(right.jacket_upload_queue).length * 2);
      const leftScore = (left.sold_at ? 100 : 0) + (normalizeTextList(left.jacket_missing_items).length * 5) + (normalizeTextList(left.jacket_print_queue).length * 3) + (normalizeTextList(left.jacket_upload_queue).length * 2);
      return rightScore - leftScore;
    })
    .slice(0, 8);
  const selectedChecklist = buildDealJacketChecklist(selected);
  const missingDocs = appState.leads.reduce((sum, lead) => sum + normalizeTextList(lead.jacket_missing_items).length, 0);
  const printQueueCount = appState.leads.reduce((sum, lead) => sum + normalizeTextList(lead.jacket_print_queue).length, 0);
  const uploadQueueCount = appState.leads.reduce((sum, lead) => sum + normalizeTextList(lead.jacket_upload_queue).length, 0);
  const deliveryReady = appState.leads.filter((lead) => String(lead.delivery_status || "").toUpperCase() === "DELIVERY_READY" || String(lead.jacket_status || "").toUpperCase() === "DELIVERY_READY").length;
  return {
    selected,
    jacketLeads,
    selectedChecklist,
    summaryCards: [
      {
        tone: "warm",
        label: "Jackets in play",
        title: `${jacketLeads.length} deals`,
        text: "These files need print, upload, or delivery review."
      },
      {
        tone: "calm",
        label: "Missing docs",
        title: `${missingDocs} items`,
        text: "Open jacket items that still need to be gathered."
      },
      {
        tone: "ink",
        label: "Print queue",
        title: `${printQueueCount} items`,
        text: "Docs that should print before a customer signs."
      },
      {
        tone: "gold",
        label: "Delivery ready",
        title: `${deliveryReady} deals`,
        text: "Files close to rolling into Tekion or final delivery."
      }
    ]
  };
}

function renderDealJacketTracker() {
  const jacket = buildDealJacketModel();
  appState.dealJacket = jacket;
  byId("jacket-hero-strip").innerHTML = jacket.summaryCards.map((card) => `
    <article class="metric-panel ${card.tone === "warm" ? "primary" : ""}">
      <p class="section-label">${escapeHtml(card.label)}</p>
      <strong>${escapeHtml(card.title)}</strong>
      <span>${escapeHtml(card.text)}</span>
    </article>
  `).join("");

  byId("jacket-priority-list").innerHTML = jacket.jacketLeads.map((lead) => `
    <button class="list-card finance-lead-row jacket-lead-row ${appState.selectedLeadId === lead.id ? "selected" : ""}" data-id="${lead.id}">
      <div class="list-card-top">
        <div>
          <p class="section-label">${escapeHtml(lead.full_name || "Unknown lead")}</p>
          <h4>${escapeHtml(lead.vehicle_interest || lead.desired_model || "Vehicle pending")}</h4>
        </div>
        <span class="pill ${String(lead.jacket_status || "").toUpperCase() === "DELIVERY_READY" ? "success" : "pending"}">${escapeHtml(formatHumanStatus(lead.jacket_status || lead.delivery_status, "Needs prep"))}</span>
      </div>
      <p class="list-meta">Missing ${escapeHtml(String(normalizeTextList(lead.jacket_missing_items).length))} · Print ${escapeHtml(String(normalizeTextList(lead.jacket_print_queue).length))} · Upload ${escapeHtml(String(normalizeTextList(lead.jacket_upload_queue).length))}</p>
      <p class="list-meta">${escapeHtml(lead.jacket_notes || lead.jacket_next_action || lead.next_action || "No jacket notes set yet.")}</p>
    </button>
  `).join("") || `<div class="empty-state">No deal jackets need attention yet.</div>`;

  byId("jacket-selected-name").textContent = jacket.selected.full_name || "Select a lead";
  byId("jacket-selected-pill").textContent = jacket.selected.id ? formatHumanStatus(jacket.selected.jacket_status || jacket.selected.delivery_status, "Needs prep") : "Ready";
  byId("jacket-selected-grid").innerHTML = [
    ["Jacket status", jacket.selectedChecklist.jacket_status],
    ["Readiness", `${jacket.selectedChecklist.readiness_percent}%`],
    ["Missing docs", jacket.selectedChecklist.missing_items.length ? jacket.selectedChecklist.missing_items.join(", ") : "None"],
    ["Print queue", jacket.selectedChecklist.print_queue.length ? jacket.selectedChecklist.print_queue.join(", ") : "None"],
    ["Upload queue", jacket.selectedChecklist.upload_queue.length ? jacket.selectedChecklist.upload_queue.join(", ") : "None"],
    ["Delivery status", jacket.selectedChecklist.delivery_status],
    ["Last updated", formatTimestamp(jacket.selected.jacket_last_updated_at || jacket.selected.updated_at)]
  ].map(([label, value]) => `
    <div class="detail-row">
      <label>${escapeHtml(label)}</label>
      <div>${escapeHtml(value)}</div>
    </div>
  `).join("");

  byId("jacket-next-actions").innerHTML = [
    jacket.selectedChecklist.notes,
    jacket.selectedChecklist.next_action,
    jacket.selectedChecklist.missing_items.length ? `Missing items: ${jacket.selectedChecklist.missing_items.join(", ")}` : "No missing items listed."
  ].map((text) => `<div class="activity-item"><p>${escapeHtml(text)}</p></div>`).join("");

  byId("jacket-checklist").innerHTML = jacket.selectedChecklist.items.map((item) => `
    <div class="checklist-item">
      <div>
        <strong>${escapeHtml(item.label)}</strong>
        <p>${escapeHtml(item.text)}</p>
      </div>
      <span class="checklist-status ${item.status}">${item.status === "complete" ? "Complete" : "Pending"}</span>
    </div>
  `).join("");

  const selectedLead = jacket.selected || {};
  byId("jacket-status-select").innerHTML = dealJacketStatusOptions.map(([value, label]) => `
    <option value="${value}" ${(String(selectedLead.jacket_status || "NEEDS_PREP").toUpperCase() === value) ? "selected" : ""}>${label}</option>
  `).join("");
  byId("jacket-missing-items-input").value = joinTextList(selectedLead.jacket_missing_items);
  byId("jacket-print-queue-input").value = joinTextList(selectedLead.jacket_print_queue);
  byId("jacket-upload-queue-input").value = joinTextList(selectedLead.jacket_upload_queue);
  byId("jacket-delivery-status-select").innerHTML = dealJacketStatusOptions.map(([value, label]) => `
    <option value="${value}" ${(String(selectedLead.delivery_status || "NEEDS_PREP").toUpperCase() === value) ? "selected" : ""}>${label}</option>
  `).join("");
  byId("jacket-notes-input").value = selectedLead.jacket_notes || "";
  byId("jacket-save-button").disabled = !selectedLead.id;
  byId("jacket-status-result").textContent = summarizeActionResult(appState.dealJacketResult) || "Deal jacket changes will show here after you save.";

  document.querySelectorAll(".jacket-lead-row").forEach((button) => {
    button.addEventListener("click", async () => {
      appState.selectedLeadId = button.dataset.id;
      await loadLeadDetail(button.dataset.id);
      renderLeads();
      switchScreen("deal-jacket");
    });
  });

  byId("jacket-save-button").onclick = async () => {
    if (!selectedLead.id) return;
    const payload = {
      jacket_status: byId("jacket-status-select").value,
      jacket_missing_items: normalizeTextList(byId("jacket-missing-items-input").value),
      jacket_print_queue: normalizeTextList(byId("jacket-print-queue-input").value),
      jacket_upload_queue: normalizeTextList(byId("jacket-upload-queue-input").value),
      delivery_status: byId("jacket-delivery-status-select").value,
      jacket_notes: byId("jacket-notes-input").value
    };
    appState.dealJacketResult = await fetchJson(`/api/leads/${selectedLead.id}/deal-jacket`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    await loadLeadDetail(selectedLead.id);
    renderLeads();
    renderDealJacketTracker();
    switchScreen("deal-jacket");
  };
}

function formatEngineItemMeta(item = {}) {
  const labels = [];
  if (item.item_type) labels.push(titleCaseWords(item.item_type));
  if (item.task_title) labels.push(item.task_title);
  if (item.vehicle_interest) labels.push(item.vehicle_interest);
  if (item.phone) labels.push(item.phone);
  if (item.draft_purpose) labels.push(formatQueuePurposeLabel(item));
  if (item.approval_status) labels.push(formatHumanStatus(item.approval_status));
  if (item.activity_type) labels.push(formatActivityTypeLabel(item));
  if (item.outcome) labels.push(formatActivityOutcome(item));
  if (item.draft_channel) labels.push(titleCaseWords(item.draft_channel));
  return labels.filter(Boolean).join(" · ");
}

function isSpanishPreferredLanguage(language = "") {
  return ["SPANISH", "BILINGUAL"].includes(String(language || "").trim().toUpperCase());
}

function getTranslationDirections(lead = {}) {
  return isSpanishPreferredLanguage(lead.preferred_language)
    ? { source: "Spanish", target: "English" }
    : { source: "English", target: "Spanish" };
}

function getScriptCopy(detail, scriptKey, language) {
  const library = detail?.script_library || {};
  return library?.[scriptKey]?.[language] || "";
}

function formatTranslationPanelResult(result, lead = {}) {
  if (!result) {
    return isSpanishPreferredLanguage(lead.preferred_language)
      ? "Toyota OS can show you the customer's Spanish in English and prepare a Spanish send version only when you need it."
      : "Keep your working copy in English here. Toyota OS can prepare a Spanish send version when you need one.";
  }

  if (result.status === "ready" && result.note) {
    return result.note;
  }

  const translatedText = result?.translated_text || result?.translation?.translated_text || "";
  const sourceText = result?.source_text || "";
  const sourceLanguage = result?.source_language || result?.translation?.source_language || "";
  const targetLanguage = result?.target_language || result?.translation?.target_language || "";

  if (!translatedText) {
    return "Translation help will appear here.";
  }

  if (String(targetLanguage).toLowerCase() === "english") {
    return `English meaning:\n${translatedText}\n\nOriginal ${sourceLanguage || "source"}:\n${sourceText}`;
  }

  if (String(targetLanguage).toLowerCase() === "spanish") {
    return `English working copy:\n${sourceText}\n\nSpanish send version:\n${translatedText}`;
  }

  return translatedText;
}

function formatCallIntelligenceResult(result, detail = {}) {
  const lead = detail?.lead || {};
  if (!result) {
    return "Toyota OS can analyze the latest recorded call or a pasted transcript and turn it into next steps.";
  }
  if (result.error) {
    return `Call intelligence failed: ${result.error}`;
  }
  if (result.status === "waiting") {
    return result.summary || "No recent call transcript is available yet.";
  }
  const summary = result.analysis?.summary || result.summary || "";
  const wantsSource = result.analysis?.customer_wants || result.customer_wants || [];
  const objectionsSource = result.analysis?.objections || result.objections || [];
  const backendSource = result.analysis?.backend_products_interest || result.backend_products_interest || [];
  const wants = Array.isArray(wantsSource) ? wantsSource.join(" · ") : "";
  const objections = Array.isArray(objectionsSource) ? objectionsSource.join(" · ") : "";
  const backend = Array.isArray(backendSource) ? backendSource.map((item) => titleCaseWords(item)).join(" · ") : "";
  const nextAction = result.analysis?.next_action || result.next_action || lead.next_action || "";
  return [
    summary ? `Summary: ${summary}` : "",
    wants ? `Wants: ${wants}` : "",
    objections ? `Objections: ${objections}` : "",
    backend ? `Backend signals: ${backend}` : "",
    nextAction ? `Next action: ${nextAction}` : ""
  ].filter(Boolean).join("\n\n") || "Call intelligence is ready.";
}

function getActiveCallIntelligence(detail = {}) {
  return appState.callIntelligenceResult?.call_intelligence || detail?.call_intelligence || {};
}

function getCallScriptText(detail = {}) {
  const lead = detail?.lead || {};
  const script =
    appState.callIntelligenceResult?.analysis?.call_script
    || appState.callIntelligenceResult?.call_intelligence?.next_call_script
    || detail?.call_intelligence?.next_call_script
    || "";
  return cleanDisplayText(script, {
    leadName: lead.full_name?.trim() || "there",
    userName: "Jack"
  });
}

function buildCallSummaryCards(detail = {}) {
  const callIntelligence = getActiveCallIntelligence(detail);
  const wants = Array.isArray(callIntelligence.wants) ? callIntelligence.wants.filter(Boolean) : [];
  const backendSignals = Array.isArray(callIntelligence.backend_signals) ? callIntelligence.backend_signals.filter(Boolean) : [];
  return [
    {
      tone: "warm",
      label: "Call read",
      title: callIntelligence.summary ? "Customer angle captured" : "Awaiting call read",
      text: summarizeText(callIntelligence.summary || "Run call intelligence after the next conversation to lock in the customer angle.", 150)
    },
    {
      tone: "calm",
      label: "Buying cues",
      title: wants[0] || "No buying cue yet",
      text: wants.length > 1
        ? summarizeText(wants.slice(1, 3).join(", "), 120)
        : "Toyota OS will surface the strongest buying language from the call."
    },
    {
      tone: "gold",
      label: "Backend opening",
      title: backendSignals[0] ? titleCaseWords(backendSignals[0]) : "Listen for ownership pain",
      text: backendSignals.length > 1
        ? summarizeText(backendSignals.slice(1, 3).map((item) => titleCaseWords(item)).join(", "), 120)
        : "Watch for payment, coverage, and long-term ownership language."
    },
    {
      tone: "ink",
      label: "Next move",
      title: callIntelligence.next_action ? summarizeText(callIntelligence.next_action, 70) : "Set the next touch",
      text: callIntelligence.latest_call_at
        ? `Last analyzed ${formatTimestamp(callIntelligence.latest_call_at)}.`
        : "Toyota OS will keep this updated after each analyzed call."
    }
  ];
}

function buildCallScriptOutline(detail = {}) {
  const lead = detail?.lead || {};
  const callIntelligence = getActiveCallIntelligence(detail);
  const wants = Array.isArray(callIntelligence.wants) ? callIntelligence.wants.filter(Boolean) : [];
  const backendSignals = Array.isArray(callIntelligence.backend_signals) ? callIntelligence.backend_signals.filter(Boolean) : [];
  return [
    {
      title: "Re-open",
      text: `Confirm ${lead.vehicle_interest || "the vehicle"} and anchor to ${wants[0] || "the biggest thing they cared about last time"}.`
    },
    {
      title: "Question",
      text: wants[1]
        ? `Ask whether ${String(wants[1]).toLowerCase()} is still the biggest factor today.`
        : "Ask what has to feel right for them to move forward."
    },
    {
      title: "Value bridge",
      text: backendSignals[0]
        ? `Bridge into ${titleCaseWords(backendSignals[0])} only after the payment and ownership picture feels clear.`
        : "Bridge from the payment lane into one ownership-protection option that actually helps."
    },
    {
      title: "Close",
      text: callIntelligence.next_action || "Ask for the next appointment, numbers review, or in-store step."
    }
  ];
}

function getLatestDraftSource(detail) {
  const latestDraft = (detail?.queue || []).find((item) => String(item?.message_body || "").trim());
  if (!latestDraft) return "";
  return cleanDisplayText(latestDraft.message_body, {
    leadName: detail?.lead?.full_name?.trim() || "there",
    userName: "Jack"
  })
    .replace(/My note for today is to\s+/i, "I wanted to ")
    .replace(/see if you are still interested/gi, "see where things stand for you")
    .replace(/What works best for you\?/gi, "What would you like to look at first?")
    .replace(/\s+\./g, ".")
    .trim();
}

function getLatestInboundSource(detail) {
  const latestInbound = (detail?.activity || []).find((item) => {
    const direction = String(item?.direction || "").toUpperCase();
    const activityType = String(item?.activity_type || "").toLowerCase();
    return String(item?.content || "").trim() && (direction === "INBOUND" || activityType === "customer_reply");
  });
  if (!latestInbound) return "";
  return cleanDisplayText(latestInbound.content || "", {
    leadName: detail?.lead?.full_name?.trim() || "there",
    userName: "Jack"
  });
}

function getLatestCallSource(detail) {
  const latestCall = (detail?.activity || []).find((item) => {
    const activityType = String(item?.activity_type || "").toLowerCase();
    const outcome = String(item?.outcome || "").toLowerCase();
    return String(item?.content || "").trim() && (activityType === "call_capture" || outcome.includes("call"));
  });
  if (!latestCall) return "";
  return cleanDisplayText(latestCall.content || "", {
    leadName: detail?.lead?.full_name?.trim() || "there",
    userName: "Jack"
  });
}

function formatQueueWorkflowLabel(item) {
  const workflow = (item?.source_workflow || "").trim();
  const labels = {
    toyota_new_lead_intake: "New lead intake",
    toyota_qualification_discovery: "Qualification follow-up",
    toyota_replan_from_now: "Replan assistant",
    toyota_daily_command_os: "Daily command planner",
    ui_engine_sms_draft: "Assistant draft",
    ui_manual_email_draft: "Manual email draft",
    ui_call_script_draft: "Call script follow-up"
  };
  return labels[workflow] || titleCaseWords(workflow) || "Toyota OS";
}

function formatQueuePurposeLabel(item) {
  const purpose = (item?.draft_purpose || "").trim();
  const labels = {
    new_lead_first_touch: "First touch",
    qualification_question: "Qualification question",
    follow_up: "Follow-up",
    call_script_follow_up: "Call script follow-up",
    engine_top3_text_suggestion: "Top priority follow-up",
    engine_follow_up_suggestion: "Follow-up suggestion",
    manual_email_follow_up: "Email follow-up"
  };
  return labels[purpose] || titleCaseWords(purpose) || "Draft";
}

function formatQueueSafetyLabel(item) {
  const status = (item?.safety_check_status || "NOT_RUN").trim().toUpperCase();
  if (status === "NOT_RUN") return "Pending safety check";
  if (status === "PASSED") return item?.sent_at ? `Sent ${formatTimestamp(item.sent_at)}` : "Ready to send";
  if (status === "BLOCKED") return item?.safety_block_reason ? `Blocked: ${item.safety_block_reason}` : "Blocked for review";
  return titleCaseWords(status);
}

function formatQueueLeadName(item) {
  return item?.full_name?.trim() || item?.vehicle_interest?.trim() || "Toyota OS draft";
}

function formatQueueMessageBody(item) {
  const leadName = item?.full_name?.trim() || "there";
  const userName = "Jack";
  const cleaned = cleanDisplayText(item?.message_body || "", { leadName, userName });
  return cleaned
    .replace(/My note for today is to\s+/i, "I wanted to ")
    .replace(/\s+\./g, ".")
    .trim();
}

function formatCurrency(value) {
  const number = Number(value);
  if (Number.isNaN(number)) return null;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0
  }).format(number);
}

function formatActivityLeadName(item = {}) {
  const leadName = String(item.lead_name || "").trim();
  if (leadName) return leadName;

  const content = String(item.content || "");
  const directLead = content.match(/New lead intake:\s*([^-]+?)\s*-\s*/i);
  if (directLead?.[1]?.trim()) return directLead[1].trim();

  if (item.activity_type === "deal_economics_updated") return "Deal tracker";
  if (item.activity_type === "qualification_question_queued") return "Qualification workflow";
  if (item.activity_type === "customer_reply") return "Customer reply";
  if (item.activity_type === "call_capture") return "Call recap";
  if (item.activity_type === "call_outcome_logged") return "Call outcome";
  if (item.activity_type === "lead_intake") return "Lead intake";
  return "Toyota OS";
}

function formatActivityOutcome(item = {}) {
  const activityType = String(item.activity_type || "");
  const outcome = String(item.outcome || "").trim();
  if (!outcome) return "Logged";
  if (outcome === "SENT_PLACEHOLDER") return "Sent";
  if (outcome === "processed_and_queued_for_approval") return "Queued for review";
  if (outcome === "queued_for_review") return "Queued for review";
  if (outcome === "manual_recap") return "Manual recap";
  if (outcome === "deal_economics_saved") return "Deal economics saved";
  if (activityType === "call_outcome_logged") return formatHumanStatus(outcome, "Call outcome saved");
  if (activityType === "customer_reply" && outcome.startsWith("qualification_extracted")) {
    return "Qualification captured";
  }
  return titleCaseWords(outcome);
}

function formatActivityTypeLabel(item = {}) {
  const activityType = String(item.activity_type || "");
  const overrides = {
    message_sent: "Outbound message",
    qualification_question_queued: "Qualification question",
    customer_reply: "Customer reply",
    call_capture: "Call capture",
    call_outcome_logged: "Call outcome",
    lead_intake: "Lead intake",
    deal_economics_updated: "Deal economics"
  };
  return overrides[activityType] || titleCaseWords(activityType) || "Activity";
}

function formatActivityContent(item = {}) {
  const activityType = String(item.activity_type || "");
  const content = String(item.content || "").trim();
  if (!content) return "No detail was recorded for this activity.";

  if (content.includes("Approval queue row undefined")) {
    return "A qualification follow-up was created and queued for review.";
  }

  if (activityType === "lead_intake") {
    const parts = content.replace(/^New lead intake:\s*/i, "").split("-").map((part) => part.trim()).filter(Boolean);
    if (parts.length >= 2) {
      return `New lead created for ${parts[0]} on ${parts[1]}.`;
    }
    if (parts.length === 1) {
      return `New lead created for ${parts[0]}.`;
    }
    return "New lead created and routed into the approval workflow.";
  }

  if (activityType === "call_outcome_logged") {
    try {
      const payload = JSON.parse(content);
      const outcome = payload.call_outcome ? formatHumanStatus(payload.call_outcome) : "Call outcome saved";
      const nextAction = payload.next_action ? ` Next move: ${payload.next_action}` : "";
      const note = payload.notes ? ` Note: ${payload.notes}` : "";
      return `${outcome}.${nextAction}${note}`.trim();
    } catch {
      return "Call outcome saved.";
    }
  }

  if (activityType === "deal_economics_updated" && content.startsWith("{")) {
    try {
      const parsed = JSON.parse(content);
      const details = [];
      if (Number(parsed.front_gross || 0) > 0) details.push(`front ${formatCurrency(parsed.front_gross)}`);
      if (Number(parsed.backend_gross || 0) > 0) details.push(`backend ${formatCurrency(parsed.backend_gross)}`);
      if (Number(parsed.net_profit || 0) > 0) details.push(`net ${formatCurrency(parsed.net_profit)}`);
      if (parsed.still_name) {
        const stillAmount = Number(parsed.still_bonus_amount || 0);
        details.push(stillAmount > 0 ? `${parsed.still_name} (${formatCurrency(stillAmount)})` : parsed.still_name);
      }
      if (details.length) {
        return `Updated deal economics: ${details.join(", ")}.`;
      }
      return "Deal economics were updated, but no front, backend, or still values are set yet.";
    } catch {
      return "Deal economics were updated.";
    }
  }

  return content;
}

function detectPromptKind(prompt = "", result = null) {
  const normalized = String(prompt || "").toLowerCase();
  if (normalized.includes("morning briefing") || normalized.includes("agenda") || normalized.includes("day look")) {
    return "briefing";
  }
  if (normalized.includes("workday") || normalized.includes("power block") || normalized.includes("call block") || normalized.includes("appointment-set block")) {
    return "workday_plan";
  }
  if (normalized.includes("i'm back") || normalized.includes("im back") || normalized.includes("pick up when i get back") || normalized.includes("break for lunch")) {
    return "resume_plan";
  }
  if (normalized.includes("approval") || normalized.includes("draft") || normalized.includes("blocked")) {
    return "queue_action";
  }
  if (result?.actions?.length && result.actions.some((action) => String(action.type || "").includes("queue"))) {
    return "queue_action";
  }
  return "general";
}

function describeActionType(actionType = "") {
  const mapping = {
    create_sms_draft: "Draft created",
    approve_queue_item: "Draft approved",
    replay_queue_item: "Replay dispatched",
    sync_calendar: "Calendar sync",
    hold_queue_item: "Draft held",
    edit_queue_item: "Draft edited",
    queue_top_texts: "Top texts queued",
    open_lead: "Lead opened",
    filter_queue: "Queue filtered"
  };
  return mapping[actionType] || "System action";
}

function buildSummaryCards(result) {
  if (!result) {
    return [{
      tone: "warm",
      label: "Today",
      title: "No briefing yet",
      text: "Ask Toyota OS for your morning briefing, a workday plan, or who to call first."
    }];
  }

  const items = Array.isArray(result.items) ? result.items : [];
  const type = detectPromptKind(result.prompt, result);
  const cards = [{
    tone: "primary",
    label: type === "briefing" ? "Morning Briefing" : type === "workday_plan" ? "Workday Plan" : type === "resume_plan" ? "Resume Point" : type === "queue_action" ? "Queue Move" : "Toyota OS",
    title: result.brief || "Toyota OS update",
    text: summarizeText(result.answer || "Toyota OS is ready for the next instruction.", 210)
  }];

  if (items.length) {
    const first = items[0];
    cards.push({
      tone: "calm",
      label: "Top Priority",
      title: first.title || first.full_name || first.task_title || first.vehicle_interest || "Next move",
      text: summarizeText(first.detail || first.draft_message || first.next_action || first.content || "Toyota OS surfaced this as the top operational item.", 150)
    });
  }

  if (Array.isArray(result.suggested_actions) && result.suggested_actions.length) {
    cards.push({
      tone: "ink",
      label: "Suggested Actions",
      title: `${result.suggested_actions.length} follow-up moves`,
      text: summarizeText(result.suggested_actions.slice(0, 3).join(" • "), 160)
    });
  } else if (Array.isArray(result.actions) && result.actions.length) {
    cards.push({
      tone: "ink",
      label: "Available Controls",
      title: `${result.actions.length} assistant actions`,
      text: summarizeText(result.actions.map((action) => action.label || action.type || "Action").slice(0, 3).join(" • "), 160)
    });
  }

  return cards.slice(0, 3);
}

function createConversationEntry(role, label, text, meta = {}) {
  return {
    role,
    label,
    text,
    time: formatClock(),
    kind: meta.kind || "general",
    payload: meta.payload || null,
    title: meta.title || "",
    chips: meta.chips || []
  };
}

function ensureAudioContext() {
  if (!audioContext) {
    const AudioContextCtor = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextCtor) return null;
    audioContext = new AudioContextCtor();
  }
  if (audioContext.state === "suspended") {
    audioContext.resume().catch(() => {});
  }
  return audioContext;
}

function playUiTone(kind) {
  const context = ensureAudioContext();
  if (!context) return;
  const config = {
    listening: { frequency: 392, duration: 0.08, volume: 0.018, type: "sine" },
    response: { frequency: 523.25, duration: 0.1, volume: 0.016, type: "triangle" },
    complete: { frequency: 659.25, duration: 0.09, volume: 0.014, type: "sine" }
  }[kind];
  if (!config) return;
  const oscillator = context.createOscillator();
  const gainNode = context.createGain();
  const now = context.currentTime;
  oscillator.connect(gainNode);
  gainNode.connect(context.destination);
  oscillator.type = config.type;
  oscillator.frequency.setValueAtTime(config.frequency, now);
  gainNode.gain.setValueAtTime(0.0001, now);
  gainNode.gain.exponentialRampToValueAtTime(config.volume, now + 0.01);
  gainNode.gain.exponentialRampToValueAtTime(0.0001, now + config.duration);
  oscillator.start(now);
  oscillator.stop(now + config.duration + 0.01);
}

function switchScreen(name) {
  window.location.hash = name;
  document.querySelectorAll(".rail-link").forEach((button) => {
    button.classList.toggle("active", button.dataset.screen === name);
  });

  document.querySelectorAll(".screen").forEach((screen) => {
    screen.classList.toggle("visible", screen.id === `screen-${name}`);
  });

  const meta = screens[name];
  byId("screen-eyebrow").textContent = meta.eyebrow;
  byId("screen-title").textContent = meta.title;
  byId("screen-subcopy").textContent = meta.subcopy;

  if (isMobileLayout()) {
    setMobileNavState(false);
  }
}

function renderSystemStatus() {
  const summary = appState.missionControl?.summary || {};
  const exec = summary.latest_execution || {};
  const items = [
    {
      dot: "live",
      title: "Intake live",
      text: exec.id ? `Execution ${exec.id} · ${formatHumanStatus(exec.status, "Healthy")}` : "No execution yet"
    },
    {
      dot: "warm",
      title: "Queue active",
      text: `${summary.pending_queue || 0} pending first-touch drafts`
    },
    {
      dot: "idle",
      title: "CRM target",
      text: "DriveCentric adapter should be the priority path"
    }
  ];

  byId("system-status").innerHTML = items.map((item) => `
    <div class="status-item">
      <span class="status-dot ${item.dot}"></span>
      <div>
        <strong>${item.title}</strong>
        <p>${item.text}</p>
      </div>
    </div>
  `).join("");
}

function renderMissionControl() {
  const summary = appState.missionControl?.summary || {};
  const benchmarks = appState.missionControl?.benchmarks || {};
  const selected = appState.missionControl?.selected_lead || {};
  const latestExecution = summary.latest_execution || {};
  const cards = [
    {
      primary: true,
      label: "Today",
      title: "Lead intake now lands as a usable workflow.",
      text: "Webhook -> score -> task -> draft -> approval queue -> activity log"
    },
    {
      label: "CRM",
      title: "DriveCentric",
      text: "Session 9 should harden around the actual Toyota CRM, not a generic-first assumption."
    },
    {
      label: "Latest Run",
      title: latestExecution.id ? `Execution ${latestExecution.id}` : "No execution",
      text: latestExecution.status ? `Status: ${formatHumanStatus(latestExecution.status)}` : "Awaiting runtime data"
    },
    {
      label: "Pending Review",
      title: `${summary.pending_queue || 0} drafts`,
      text: selected.full_name ? `Newest lead: ${selected.full_name}` : "No lead selected"
    }
  ];

  byId("hero-strip").innerHTML = cards.map((card) => `
    <article class="metric-panel ${card.primary ? "primary" : ""}">
      <p class="section-label">${card.label}</p>
      <strong>${card.title}</strong>
      <span>${card.text}</span>
    </article>
  `).join("");

  byId("mc-lead-name").textContent = selected.full_name || "No lead selected";
  byId("mc-lead-status").textContent = formatHumanStatus(selected.approval_status || selected.status, "No status");
  byId("mc-lead-score").textContent = selected.lead_score ?? "-";
  byId("mc-lead-urgency").textContent = selected.urgency_score ?? "-";
  byId("mc-task-status").textContent = formatHumanStatus(selected.task_status, "None");
  byId("mc-lead-vehicle").textContent = selected.vehicle_interest || "-";
  byId("mc-lead-source").textContent = selected.source || "-";
  byId("mc-next-action").textContent = selected.next_action || "-";
  byId("mc-summary").textContent = selected.ai_summary || "-";
  byId("mc-draft-message").textContent = selected.latest_draft || "No pending draft available.";
  byId("mc-draft-pill").textContent = formatHumanStatus(selected.approval_status, "No queue item");
  byId("mc-runtime-pill").textContent = formatHumanStatus(latestExecution.status, "Live");

  byId("trace-list").innerHTML = (appState.missionControl?.runtime_trace || []).map((item) => `
    <div class="trace-row">
      <span class="trace-state">${formatHumanStatus(item.state, "Live")}</span>
      <span class="trace-text">${item.label}</span>
    </div>
  `).join("");

  const activity = appState.missionControl?.recent_activity || [];
  byId("activity-list").innerHTML = activity.map((item) => `
    <div class="activity-item">
      <time>${formatTimestamp(item.created_at)}</time>
      <p><strong>${escapeHtml(formatActivityLeadName(item))}</strong> - ${escapeHtml(formatActivityTypeLabel(item))} - ${escapeHtml(formatActivityOutcome(item))}</p>
      <p>${escapeHtml(formatActivityContent(item))}</p>
    </div>
  `).join("") || `<div class="empty-state">No activity logged yet.</div>`;

  const sections = [
    {
      title: "Lead Flow",
      items: [
        ["New leads today", formatMetric(benchmarks.lead_flow?.new_leads_today)],
        ["With phone", formatMetric(benchmarks.lead_flow?.pct_with_phone, "%")],
        ["Contacted <10m", formatMetric(benchmarks.lead_flow?.pct_contacted_10m, "%")]
      ]
    },
    {
      title: "Conversion Funnel",
      items: [
        ["Contact -> response", formatMetric(benchmarks.conversion_funnel?.contact_response_rate, "%")],
        ["Response -> appt", formatMetric(benchmarks.conversion_funnel?.response_appointment_rate, "%")],
        ["Appt -> show", formatMetric(benchmarks.conversion_funnel?.appointment_show_rate, "%")],
        ["Show -> close", formatMetric(benchmarks.conversion_funnel?.show_close_rate, "%")]
      ]
    },
    {
      title: "Speed",
      items: [
        ["Avg first contact", formatMetric(benchmarks.speed?.avg_first_contact_minutes, " min")],
        ["Avg follow-up gap", formatMetric(benchmarks.speed?.avg_followup_gap_hours, " hr")],
        ["Touches per lead", formatMetric(benchmarks.speed?.avg_touches_per_lead)]
      ]
    },
    {
      title: "Pipeline Health",
      items: [
        ["Active leads", formatMetric(benchmarks.pipeline_health?.active_leads)],
        ["Stalled >48h", formatMetric(benchmarks.pipeline_health?.stalled_leads_48h)],
        ["Hot leads", formatMetric(benchmarks.pipeline_health?.hot_leads)]
      ]
    },
    {
      title: "Execution Quality",
      items: [
        ["Approved messages", formatMetric(benchmarks.execution_quality?.pct_messages_approved, "%")],
        ["Blocked messages", formatMetric(benchmarks.execution_quality?.pct_messages_blocked, "%")],
        ["Avg score sold", formatMetric(benchmarks.execution_quality?.avg_lead_score_sold)],
        ["Tasks completion", formatMetric(benchmarks.execution_quality?.tasks_completion_rate, "%")]
      ]
    },
    {
      title: "Compensation",
      items: [
        ["Units this week", formatMetric(benchmarks.compensation?.units_sold_this_week)],
        ["Unit tier bonus", `$${formatMetric(benchmarks.compensation?.unit_tier_bonus)}`],
        ["Stills bonus", `$${formatMetric(benchmarks.compensation?.stills_bonus)}`],
        ["Weekly net", `$${formatMetric(benchmarks.compensation?.weekly_net_profit)}`],
        ["Gross to $27k", `$${formatMetric(benchmarks.compensation?.gross_to_bonus_goal)}`],
        ["Est. total bonus", `$${formatMetric(benchmarks.compensation?.estimated_total_bonus)}`]
      ]
    }
  ];

  byId("benchmark-grid").innerHTML = sections.map((section) => `
    <article class="metric-panel">
      <p class="section-label">${section.title}</p>
      ${section.items.map(([label, value]) => `<div class="detail-row"><label>${label}</label><div>${value}</div></div>`).join("")}
    </article>
  `).join("");

  const targetLines = benchmarks.benchmark_targets || {};
  const notes = [
    `Targets: response ${targetLines.response_rate || "-"}, appointment ${targetLines.appointment_set_rate || "-"}, show ${targetLines.show_rate || "-"}, close ${targetLines.close_rate || "-"}.`,
    benchmarks.notes?.window || "",
    benchmarks.notes?.inference || "",
    benchmarks.notes?.backend || "",
    benchmarks.notes?.compensation || ""
  ].filter(Boolean);
  byId("benchmark-notes").innerHTML = notes.map((note) => `<div class="activity-item"><p>${note}</p></div>`).join("");

  const backendOpportunity = benchmarks.backend_opportunity || {};
  const backendProductsMix = benchmarks.backend_products || {};
  const dealIntelCards = [
    {
      label: "Backend Interest",
      title: formatMetric(backendOpportunity.leads_with_backend_interest),
      text: `${formatMetric(backendOpportunity.backend_interest_rate, "%")} of current leads are showing meaningful backend appetite.`,
      primary: true
    },
    {
      label: "High Value",
      title: formatMetric(backendOpportunity.high_backend_value_leads),
      text: "Leads marked high or very high for backend value potential."
    },
    {
      label: "Finance Ready",
      title: formatMetric(backendOpportunity.finance_ready_leads),
      text: "Leads ready to talk structure, payments, or preapproval."
    },
    {
      label: "Product Pull",
      title: `${formatMetric(backendProductsMix.warranty_interest)} / ${formatMetric(backendProductsMix.gap_interest)}`,
      text: `Warranty interest vs GAP interest. Avg backend score ${formatMetric(backendOpportunity.avg_backend_interest_score)}.`
    },
    {
      label: "Weekly Pay",
      title: `$${formatMetric(benchmarks.compensation?.estimated_total_bonus)}`,
      text: `${formatMetric(benchmarks.compensation?.units_sold_this_week)} sold this week. Next rate $${formatMetric(benchmarks.compensation?.next_unit_rate)}.`
    }
  ];
  byId("deal-intel-grid").innerHTML = dealIntelCards.map((card) => `
    <article class="intel-card ${card.primary ? "primary" : ""}">
      <span>${card.label}</span>
      <strong>${card.title}</strong>
      <p>${card.text}</p>
    </article>
  `).join("");
}

function renderQueue() {
  const visibleQueue = appState.queue.filter((item) => {
    if (appState.queueFilter === "blocked") {
      return item.safety_check_status === "BLOCKED";
    }
    if (appState.queueFilter === "pending") {
      return item.approval_status === "PENDING";
    }
    return true;
  });
  byId("queue-list").innerHTML = visibleQueue.map((item) => `
    <article class="list-card">
      <div class="list-card-top">
        <div>
          <p class="section-label">${escapeHtml(formatQueueLeadName(item))}</p>
          <h4>${escapeHtml(item.vehicle_interest || formatQueuePurposeLabel(item))}</h4>
        </div>
        <span class="pill ${item.safety_check_status === "PASSED" ? "success" : item.approval_status === "PENDING" ? "pending" : "warm"}">${item.approval_status}</span>
      </div>
      <p class="list-meta">${escapeHtml(formatQueueWorkflowLabel(item))} - ${escapeHtml(formatQueuePurposeLabel(item))} - ${escapeHtml(formatTimestamp(item.created_at))}</p>
      <p class="list-meta">${escapeHtml(formatQueueSafetyLabel(item))}</p>
      <div class="draft-message compact-draft">${escapeHtml(formatQueueMessageBody(item)).replace(/\n/g, "<br>")}</div>
      <div class="button-row compact">
        <button class="solid-button queue-action" data-action="approve" data-id="${item.id}" ${item.sent_at ? "disabled" : ""}>Approve</button>
        <button class="ghost-button queue-edit" data-id="${item.id}" data-message="${encodeURIComponent(formatQueueMessageBody(item) || "")}" ${item.sent_at ? "disabled" : ""}>Edit</button>
        <button class="ghost-button queue-action" data-action="hold" data-id="${item.id}" ${item.sent_at ? "disabled" : ""}>Hold</button>
        ${item.approval_status === "APPROVED" && !item.sent_at ? `<button class="ghost-button queue-action" data-action="replay" data-id="${item.id}">Replay Dispatch</button>` : ""}
      </div>
    </article>
  `).join("") || `<div class="empty-state">No queue rows match the current filter.</div>`;

  document.querySelectorAll(".queue-action").forEach((button) => {
    button.addEventListener("click", async () => {
      await fetchJson(`/api/queue/${button.dataset.id}/${button.dataset.action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}"
      });
      await loadAll();
      switchScreen("approval-queue");
    });
  });

  document.querySelectorAll(".queue-edit").forEach((button) => {
    button.addEventListener("click", async () => {
      const nextMessage = window.prompt("Edit draft message", decodeURIComponent(button.dataset.message || ""));
      if (nextMessage === null) return;
      await fetchJson(`/api/queue/${button.dataset.id}/edit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: nextMessage })
      });
      await loadAll();
      switchScreen("approval-queue");
    });
  });
}

function renderLeads() {
  const rankedLeads = [...appState.leads].sort((left, right) => leadUnitVelocityScore(right) - leadUnitVelocityScore(left));
  byId("lead-list").innerHTML = rankedLeads.map((lead) => `
    <button class="lead-row ${appState.selectedLeadId === lead.id ? "selected" : ""}" data-id="${lead.id}">
      <div>
        <strong>${lead.full_name || "Unknown lead"}</strong>
        <p>${lead.vehicle_interest || "Vehicle pending"} - ${lead.source || "Unknown source"} - ${lead.preferred_language || "ENGLISH"} - Backend ${lead.backend_interest_score ?? 0} - Focus ${Math.round(leadUnitVelocityScore(lead))}</p>
      </div>
      <span>${lead.lead_score ?? "-"}</span>
    </button>
  `).join("") || `<div class="empty-state">No leads found.</div>`;

  document.querySelectorAll(".lead-row").forEach((button) => {
    button.addEventListener("click", async () => {
      appState.selectedLeadId = button.dataset.id;
      await loadLeadDetail(button.dataset.id);
      renderLeads();
    });
  });
}

function renderLeadDetail(detail) {
  const currentDraft = getCurrentPaymentDraft();
  if (currentDraft?.leadId === appState.selectedLeadId) {
    appState.paymentDraft = currentDraft;
  }
  appState.leadDetail = detail;
  const lead = detail?.lead || {};
  const vehicleIntelligence = detail?.vehicle_intelligence || {};
  const scriptLibrary = detail?.script_library || {};
  const translationDirections = getTranslationDirections(lead);
  const info = [
    ["Phone", lead.phone || "-"],
    ["Email", lead.email || "-"],
    ["Language", lead.preferred_language || "-"],
    ["CRM Source", lead.source_system || "-"],
    ["Record ID", lead.source_record_id || "-"],
    ["Status", lead.status || "-"],
    ["Vehicle Interest", lead.vehicle_interest || "-"],
    ["Desired Model", lead.desired_model || vehicleIntelligence?.desired_model || "-"],
    ["Desired Trim", lead.desired_trim || vehicleIntelligence?.desired_trim || "-"],
    ["Backend Score", lead.backend_interest_score ?? "-"],
    ["Value Band", lead.backend_value_band || "-"],
    ["Finance Readiness", lead.finance_readiness || "-"],
    ["Net Profit", lead.net_profit ?? "-"],
    ["Still Bonus", lead.still_bonus_amount ?? "-"],
    ["Next Action", lead.next_action || "-"],
    ["Summary", lead.ai_summary || "-"],
    ["Updated", formatTimestamp(lead.updated_at)]
  ];

  byId("detail-lead-name").textContent = lead.full_name || "Select a lead";
  byId("lead-detail-grid").innerHTML = info.map(([label, value]) => `
    <div class="detail-row">
      <label>${label}</label>
      <div>${value}</div>
    </div>
  `).join("");

  byId("lead-task-list").innerHTML = (detail?.tasks || []).map((task) => `
    <div class="activity-item">
      <time>${task.status} - ${formatTimestamp(task.created_at)}</time>
      <p><strong>${task.title}</strong></p>
      <p>${task.description || ""}</p>
    </div>
  `).join("") || `<div class="empty-state">No tasks for this lead.</div>`;

  const catalogReference = vehicleIntelligence.catalog_reference || {};
  const intelligenceInfo = [
    ["Match", vehicleIntelligence.catalog_reference?.display_name || lead.vehicle_interest || "No Toyota match yet"],
    ["Year", vehicleIntelligence.desired_year || lead.desired_year || "-"],
    ["Trim", vehicleIntelligence.desired_trim || lead.desired_trim || "-"],
    ["Powertrain", vehicleIntelligence.desired_powertrain || lead.desired_powertrain || "-"],
    ["Body Style", vehicleIntelligence.desired_body_style || lead.desired_body_style || "-"],
    ["Base MSRP", catalogReference.base_msrp ? formatUsd(catalogReference.base_msrp) : "-"],
    ["Match Confidence", vehicleIntelligence.vehicle_match_confidence ? `${Math.round(vehicleIntelligence.vehicle_match_confidence * 100)}%` : "-"]
  ];
  byId("vehicle-intelligence-grid").innerHTML = intelligenceInfo.map(([label, value]) => `
    <div class="detail-row">
      <label>${label}</label>
      <div>${value}</div>
    </div>
  `).join("");

  byId("vehicle-selling-points").innerHTML = (vehicleIntelligence.selling_points || []).map((point) => `
    <div class="activity-item">
      <time>Selling Point</time>
      <p>${escapeHtml(point)}</p>
    </div>
  `).join("") || `<div class="empty-state">Toyota OS has not matched this lead to a catalog vehicle yet.</div>`;

  byId("vehicle-feature-highlights").innerHTML = (vehicleIntelligence.feature_highlights || []).map((point) => `
    <div class="activity-item">
      <time>Feature Highlight</time>
      <p>${escapeHtml(point)}</p>
    </div>
  `).join("") || "";

  byId("vehicle-talk-track").innerHTML = (vehicleIntelligence.talk_track || []).map((point) => `
    <div class="activity-item">
      <time>Talk Track</time>
      <p>${escapeHtml(point)}</p>
    </div>
  `).join("") || "";

  byId("vehicle-intelligence-result").textContent = describeVehicleIntelligence(appState.vehicleIntelligenceResult, vehicleIntelligence);
  const backendMenu = buildBackendMenuCopilot(lead, vehicleIntelligence);
  appState.backendMenuCopilot = backendMenu;
  byId("backend-menu-summary").innerHTML = [
    {
      tone: "warm",
      label: "Strategy",
      title: backendMenu.strategy_label,
      text: backendMenu.strategy_reason
    },
    {
      tone: "calm",
      label: "Top focus",
      title: backendMenu.recommended_products[0]?.label || "Not set yet",
      text: backendMenu.recommended_products.length
        ? `${backendMenu.recommended_products.slice(0, 3).map((item) => item.label).join(" · ")}`
        : "Run the menu builder to surface the first products to show."
    },
    {
      tone: "ink",
      label: "Estimated lift",
      title: backendMenu.estimated_lift,
      text: "Rough monthly equivalent for the recommended menu."
    },
    {
      tone: "gold",
      label: "Menu goal",
      title: "Present the backend menu",
      text: backendMenu.menu_goal || "Show the customer the protection and ownership options that make sense."
    }
  ].map((card) => `
    <article class="summary-tile ${card.tone}">
      <span>${escapeHtml(card.label)}</span>
      <strong>${escapeHtml(card.title)}</strong>
      <p>${escapeHtml(card.text)}</p>
    </article>
  `).join("");
  byId("backend-menu-recommendations").innerHTML = backendMenu.recommended_products.map((product, index) => `
    <article class="backend-menu-card">
      <div class="backend-menu-card-header">
        <div>
          <p class="section-label">${escapeHtml(product.category || "Backend product")}</p>
          <h4>${escapeHtml(`${index + 1}. ${product.label}`)}</h4>
        </div>
        <span class="backend-menu-pill">${escapeHtml(product.monthly_impact)}</span>
      </div>
      <div class="backend-menu-badges">
        <span class="backend-menu-pill">${escapeHtml(product.lead_in)}</span>
      </div>
      <p><strong>Why:</strong> ${escapeHtml(product.reason)}</p>
      <p><strong>Say it:</strong> ${escapeHtml(product.script)}</p>
    </article>
  `).join("") || `<div class="empty-state">Toyota OS needs a selected lead before it can build the backend menu.</div>`;
  byId("backend-menu-script").textContent = backendMenu.opening_script;
  byId("backend-menu-value-talk").innerHTML = backendMenu.customer_value_talk.map((line) => `
    <div class="activity-item">
      <time>Customer value</time>
      <p>${escapeHtml(line)}</p>
    </div>
  `).join("");
  byId("backend-menu-rationale").textContent = backendMenu.strategy_reason;
  byId("backend-menu-objection").textContent = backendMenu.objection_response;
  byId("backend-menu-next-step").textContent = backendMenu.next_step;
  byId("backend-menu-low-pressure").textContent = backendMenu.low_pressure_script;
  byId("backend-menu-flow").innerHTML = backendMenu.presentation_flow.map((step, index) => `
    <div class="plan-list-row">
      <span>${escapeHtml(`${index + 1}. ${step.title}`)}</span>
      <small>${escapeHtml(step.text)}</small>
    </div>
  `).join("");
  byId("backend-menu-apply-button").disabled = !lead.id;
  byId("backend-menu-apply-button").onclick = () => {
    const recommendedValues = new Set(backendMenu.recommended_products.map((item) => item.value));
    document.querySelectorAll("#backend-product-grid input").forEach((input) => {
      const shouldSelect = recommendedValues.has(input.value) || input.checked;
      input.checked = shouldSelect;
      input.closest(".backend-chip")?.classList.toggle("active", shouldSelect);
    });
    const backendNotes = byId("backend-notes-input");
    if (backendNotes && !backendNotes.value.trim()) {
      backendNotes.value = [
        `Backend menu strategy: ${backendMenu.strategy_label}.`,
        `Suggested opening: ${backendMenu.opening_script}`,
        `Objection handling: ${backendMenu.objection_response}`
      ].join("\n\n");
    }
    byId("backend-profile-result").textContent = "Recommended backend menu applied. Review the products and save when ready.";
  };

  const callIntelligence = getActiveCallIntelligence(detail);
  const callTranscript = appState.callIntelligenceResult?.transcript || callIntelligence.latest_transcript || getLatestCallSource(detail) || "";
  const callSummaryCards = buildCallSummaryCards(detail);
  const callScriptOutline = buildCallScriptOutline(detail);
  const callScriptText = getCallScriptText(detail);
  if (!byId("call-transcript-input").value.trim() && callTranscript) {
    byId("call-transcript-input").value = callTranscript;
  }
  byId("call-summary-strip").innerHTML = callSummaryCards.map((card) => `
    <article class="summary-tile ${card.tone}">
      <span>${escapeHtml(card.label)}</span>
      <strong>${escapeHtml(card.title)}</strong>
      <p>${escapeHtml(card.text)}</p>
    </article>
  `).join("");
  byId("call-intelligence-grid").innerHTML = [
    ["Status", formatHumanStatus(callIntelligence.status, "Ready")],
    ["Latest call", formatTimestamp(callIntelligence.latest_call_at)],
    [
      "Latest outcome",
      callIntelligence.latest_outcome
        ? `${formatHumanStatus(callIntelligence.latest_outcome)}${callIntelligence.latest_outcome_at ? ` · ${formatTimestamp(callIntelligence.latest_outcome_at)}` : ""}`
        : "Not logged yet"
    ],
    ["Customer wants", Array.isArray(callIntelligence.wants) && callIntelligence.wants.length ? callIntelligence.wants.join(", ") : "No call notes yet"],
    ["Backend signals", Array.isArray(callIntelligence.backend_signals) && callIntelligence.backend_signals.length ? callIntelligence.backend_signals.join(", ") : "No backend signals yet"],
    ["Next action", callIntelligence.next_action || "Analyze the latest call to generate one"],
    ["Language", formatHumanStatus(callIntelligence.customer_language, "Unknown")]
  ].map(([label, value]) => `
    <div class="detail-row">
      <label>${escapeHtml(label)}</label>
      <div>${escapeHtml(value || "-")}</div>
    </div>
  `).join("");
  byId("call-intelligence-signals").innerHTML = [
    callIntelligence.summary ? `Summary: ${callIntelligence.summary}` : "No call summary has been generated yet.",
    Array.isArray(callIntelligence.objections) && callIntelligence.objections.length ? `Objections: ${callIntelligence.objections.join(" · ")}` : "No objections logged yet.",
    callTranscript ? "Transcript ready from the latest recorded call." : "No call transcript has been loaded yet."
  ].map((text) => `<div class="activity-item"><p>${escapeHtml(text)}</p></div>`).join("");
  byId("call-summary-note").textContent = callIntelligence.summary
    ? `Toyota OS heard: ${summarizeText(callIntelligence.summary, 180)}`
    : "Toyota OS will summarize the customer angle here after the call is analyzed.";
  byId("call-script-outline").innerHTML = callScriptOutline.map((step) => `
    <div class="plan-list-row">
      <span>${escapeHtml(step.title)}</span>
      <small>${escapeHtml(step.text)}</small>
    </div>
  `).join("");
  byId("call-script-output").textContent = callScriptText || "Toyota OS will build the next call script here.";
  byId("call-draft-channel-email-option").disabled = !lead.email;
  if (!lead.email && byId("call-draft-channel").value === "email") {
    byId("call-draft-channel").value = "sms";
  }
  byId("call-draft-result").textContent = summarizeCallDraftResult(appState.callDraftResult);
  byId("call-outcome-select").value = appState.callOutcomeResult?.call_outcome || callIntelligence.latest_outcome || "LEFT_VOICEMAIL";
  byId("call-outcome-notes").value = appState.callOutcomeResult?.notes || callIntelligence.latest_outcome_notes || "";
  byId("call-outcome-result").textContent = summarizeCallOutcomeResult(appState.callOutcomeResult || callIntelligence);
  byId("call-intelligence-result").textContent = formatCallIntelligenceResult(appState.callIntelligenceResult || callIntelligence, detail);
  byId("vehicle-make-input").value = vehicleIntelligence.desired_make || lead.desired_make || "";
  byId("vehicle-model-input").value = vehicleIntelligence.desired_model || lead.desired_model || "";
  byId("vehicle-trim-input").value = vehicleIntelligence.desired_trim || lead.desired_trim || "";
  byId("vehicle-year-input").value = vehicleIntelligence.desired_year || lead.desired_year || "";
  byId("vehicle-powertrain-input").value = vehicleIntelligence.desired_powertrain || lead.desired_powertrain || "";
  byId("vehicle-body-style-input").value = vehicleIntelligence.desired_body_style || lead.desired_body_style || "";
  byId("language-preference-select").value = lead.preferred_language || "ENGLISH";
  byId("translate-source-language").value = translationDirections.source;
  byId("translate-target-language").value = translationDirections.target;
  if (!byId("translation-input").value.trim()) {
    byId("translation-input").value = getScriptCopy(detail, "follow_up", "english")
      || (lead.full_name
        ? `Hi ${lead.full_name}, this is Jack at Toyota in San Rafael. I can help with vehicle options, payments, and next steps whenever you're ready.`
        : "");
  }
  byId("translation-result").textContent = appState.languageProfileResult?.status === "updated" && !appState.translationResult
    ? `Language preference saved as ${appState.languageProfileResult.lead?.preferred_language || lead.preferred_language || "ENGLISH"}.`
    : formatTranslationPanelResult(appState.translationResult, lead);
  byId("translate-latest-draft-button").textContent = isSpanishPreferredLanguage(lead.preferred_language)
    ? "Prepare Spanish Version Of Latest Draft"
    : "Translate Latest Draft";
  byId("translate-latest-inbound-button").textContent = isSpanishPreferredLanguage(lead.preferred_language)
    ? "Show Latest Customer Message In English"
    : "Show Latest Customer Message In English";
  document.querySelectorAll(".script-chip").forEach((button) => {
    const scriptKey = button.dataset.scriptKey;
    const scriptLanguage = button.dataset.scriptLanguage;
    const englishScript = scriptLibrary?.[scriptKey]?.english || "";
    const spanishScript = scriptLibrary?.[scriptKey]?.spanish || "";
    if (scriptLanguage === "spanish") {
      button.textContent = scriptKey === "first_touch" ? "Prepare Spanish First Touch" : "Prepare Spanish Follow-up";
      button.dataset.englishSource = englishScript;
      button.dataset.translatedText = spanishScript;
    } else {
      button.textContent = scriptKey === "first_touch" ? "Load English First Touch" : "Load English Follow-up";
      button.dataset.englishSource = englishScript;
      button.dataset.translatedText = "";
    }
    button.onclick = () => {
      const source = button.dataset.englishSource || "";
      const translated = button.dataset.translatedText || "";
      if (!source && !translated) return;
      byId("translation-input").value = source;
      if ((button.dataset.scriptLanguage || "").toLowerCase() === "spanish") {
        byId("translate-source-language").value = "English";
        byId("translate-target-language").value = "Spanish";
        appState.translationResult = {
          status: "ok",
          source_language: "English",
          target_language: "Spanish",
          source_text: source,
          translated_text: translated
        };
      } else {
        appState.translationResult = {
          status: "ready",
          note: "English working copy loaded. When you're ready to send it in Spanish, use Prepare Spanish First Touch or Prepare Spanish Follow-up."
        };
      }
      renderLeadDetail(appState.leadDetail);
    };
  });

  byId("call-compliance-grid").innerHTML = [
    ["Recording notice", "The customer is already pre-notified that calls are recorded."],
    ["Phone prep", "Use the lead summary and backend menu before you pick up."],
    ["Goal", "Be helpful, keep the conversation moving, and make sure the menu gets presented."]
  ].map(([label, value]) => `
    <div class="detail-row">
      <label>${label}</label>
      <div>${escapeHtml(value)}</div>
    </div>
  `).join("");

  const creditTiers = vehicleIntelligence.credit_tiers || appState.vehicleCatalog?.credit_tiers || [];
  const paymentDraft = buildPaymentDraft(lead, vehicleIntelligence);
  appState.paymentDraft = paymentDraft;
  byId("payment-credit-band").innerHTML = creditTiers.map((tier) => `
    <option value="${tier.band}" ${(paymentDraft.credit_band === tier.band) ? "selected" : ""}>${tier.label}</option>
  `).join("") || `<option value="UNKNOWN">Unknown</option>`;
  byId("payment-selling-price").value = paymentDraft.selling_price;
  byId("payment-down").value = paymentDraft.down_payment;
  byId("payment-trade").value = paymentDraft.trade_in_credit;
  byId("payment-fees").value = paymentDraft.fees;
  byId("payment-tax-rate").value = paymentDraft.tax_rate;
  byId("payment-term-months").value = paymentDraft.term_months;
  byId("payment-credit-score").value = paymentDraft.credit_score;
  byId("payment-apr").value = paymentDraft.apr;
  byId("payment-target-monthly").value = paymentDraft.target_monthly_budget;
  const quote = appState.paymentQuoteResult?.quote || null;
  byId("payment-quote-grid").innerHTML = quote ? [
    ["Monthly", formatUsd(quote.monthly_payment)],
    ["Amount Financed", formatUsd(quote.amount_financed)],
    ["APR", `${quote.apr}%`],
    ["Term", `${quote.term_months} months`],
    ["Sales Tax", formatUsd(quote.sales_tax)],
    ["Total Interest", formatUsd(quote.total_interest)]
  ].map(([label, value]) => `
    <div class="detail-row">
      <label>${label}</label>
      <div>${value}</div>
    </div>
  `).join("") : `<div class="empty-state">Run a payment quote to see a real monthly estimate.</div>`;
  byId("payment-quick-quote-grid").innerHTML = (appState.paymentMatrixResult?.scenarios || []).map((scenario) => `
    <article class="quote-scenario-card">
      <p class="section-label">${scenario.label}</p>
      <h4>${formatUsd(scenario.quote.monthly_payment)} / mo</h4>
      <p>${scenario.quote.term_months} months • ${formatUsd(scenario.quote.down_payment)} down • ${scenario.quote.apr}% APR</p>
      <p>${formatUsd(scenario.quote.amount_financed)} financed</p>
    </article>
  `).join("") || `<div class="empty-state">Build quick quotes to compare terms and down-payment options at a glance.</div>`;
  byId("payment-quote-result").textContent = describePaymentQuoteResult(appState.paymentQuoteResult);

  const draftSeed = lead.full_name
    ? `Hi ${lead.full_name}, this is Jack with Toyota. I wanted to follow up${lead.vehicle_interest ? ` on the ${lead.vehicle_interest}` : ""} and see what questions you have. Let me know what you're looking for and the best time to connect.`
    : "";
  byId("lead-email-subcopy").textContent = lead.email
    ? `This draft will go to ${lead.email} and land in the approval queue as email.`
    : "This lead does not have an email address yet.";
  byId("lead-email-input").value = draftSeed;
  byId("lead-email-input").disabled = !lead.email;
  byId("lead-email-create-button").disabled = !lead.email || !lead.id;
  byId("lead-email-result").textContent = summarizeLeadEmailResult(appState.leadEmailResult);

  const productInterest = Array.isArray(lead.backend_products_interest) ? lead.backend_products_interest : [];
  byId("backend-score-input").value = lead.backend_interest_score ?? 0;
  byId("backend-score-value").textContent = lead.backend_interest_score ?? 0;
  byId("backend-value-band").value = lead.backend_value_band || "UNKNOWN";
  byId("backend-finance-readiness").value = lead.finance_readiness || "UNKNOWN";
  byId("backend-payment-preference").value = lead.payment_preference || "";
  byId("backend-notes-input").value = lead.backend_notes || "";
  byId("backend-product-grid").innerHTML = backendProducts.map((product) => `
    <label class="backend-chip ${productInterest.includes(product.value) ? "active" : ""}">
      <input type="checkbox" value="${product.value}" ${productInterest.includes(product.value) ? "checked" : ""} />
      <span>${product.label}</span>
    </label>
  `).join("");
  byId("backend-save-button").disabled = !lead.id;
  byId("backend-profile-result").textContent = summarizeBackendProfileResult(appState.backendProfileResult);

  byId("deal-sold-at").value = lead.sold_at ? new Date(lead.sold_at).toISOString().slice(0, 16) : "";
  byId("deal-front-gross").value = lead.front_gross ?? "";
  byId("deal-backend-gross").value = lead.backend_gross ?? "";
  byId("deal-net-profit").value = lead.net_profit ?? "";
  byId("deal-still-name").value = lead.still_name || "";
  byId("deal-still-amount").value = lead.still_bonus_amount ?? "";
  byId("deal-profile-result").textContent = summarizeDealProfileResult(appState.dealProfileResult);

  document.querySelectorAll("#backend-product-grid .backend-chip input").forEach((input) => {
    input.addEventListener("change", () => {
      input.closest(".backend-chip")?.classList.toggle("active", input.checked);
    });
  });

  if (typeof renderFinanceDesk === "function" && byId("screen-finance-desk")) {
    renderFinanceDesk();
  }
  if (typeof renderRouteoneBoard === "function" && byId("screen-routeone-board")) {
    renderRouteoneBoard();
  }
  if (typeof renderDealJacketTracker === "function" && byId("screen-deal-jacket")) {
    renderDealJacketTracker();
  }
}

function appendConversation(role, label, text) {
  if (!text) return;
  appState.conversationHistory = [
    ...appState.conversationHistory,
    createConversationEntry(role, label, text)
  ].slice(-24);
}

function appendConversationEntry(entry) {
  if (!entry?.text) return;
  appState.conversationHistory = [
    ...appState.conversationHistory,
    entry
  ].slice(-24);
}

function getConversationCard(entry) {
  const payload = entry?.payload || {};
  if (entry.kind === "briefing") {
    return `
      <div class="message-card briefing-card">
        <div class="message-card-header">
          <span class="message-card-kicker">Morning Briefing</span>
          <strong>${escapeHtml(entry.title || "Store opening view")}</strong>
        </div>
        <p>${escapeHtml(entry.text)}</p>
        <div class="message-card-grid">
          ${buildSummaryCards(payload).map((card) => `
            <article class="summary-tile ${escapeHtml(card.tone)}">
              <span>${escapeHtml(card.label)}</span>
              <strong>${escapeHtml(card.title)}</strong>
              <p>${escapeHtml(card.text)}</p>
            </article>
          `).join("")}
        </div>
      </div>
    `;
  }

  if (entry.kind === "workday_plan" || entry.kind === "resume_plan") {
    const items = Array.isArray(payload.items) ? payload.items.slice(0, 5) : [];
    return `
      <div class="message-card plan-card">
        <div class="message-card-header">
          <span class="message-card-kicker">${entry.kind === "resume_plan" ? "Resume Plan" : "Workday Plan"}</span>
          <strong>${escapeHtml(entry.title || "Planned work blocks")}</strong>
        </div>
        <p>${escapeHtml(entry.text)}</p>
        <div class="plan-list">
          ${items.length ? items.map((item) => `
            <div class="plan-list-row">
              <span>${escapeHtml(item.title || item.full_name || item.task_title || "Toyota OS item")}</span>
              <small>${escapeHtml(item.item_type || item.task_title || item.vehicle_interest || item.detail || "")}</small>
            </div>
          `).join("") : `<div class="empty-inline">Toyota OS did not return detailed blocks for this plan.</div>`}
        </div>
      </div>
    `;
  }

  if (entry.kind === "queue_action") {
    const chips = Array.isArray(entry.chips) ? entry.chips : [];
    return `
      <div class="message-card queue-card">
        <div class="message-card-header">
          <span class="message-card-kicker">Queue Action</span>
          <strong>${escapeHtml(entry.title || "Approval queue update")}</strong>
        </div>
        <p>${escapeHtml(entry.text)}</p>
        ${chips.length ? `<div class="message-chip-row">${chips.map((chip) => `<span class="message-chip">${escapeHtml(chip)}</span>`).join("")}</div>` : ""}
      </div>
    `;
  }

  return "";
}

function renderConversationEntry(entry) {
  return `
    <article class="conversation-bubble ${escapeHtml(entry.role)} ${escapeHtml(entry.kind || "general")}">
      <time>${escapeHtml(entry.time || "")}</time>
      <strong>${escapeHtml(entry.label || "")}</strong>
      <p>${escapeHtml(entry.text || "")}</p>
      ${getConversationCard(entry)}
    </article>
  `;
}

function renderSchedule() {
  byId("schedule-list").innerHTML = appState.schedule.map((item) => `
    <div class="schedule-item">
      <time>${formatTimestamp(item.start_time)}</time>
      <p><strong>${item.title}</strong></p>
      <p>${cleanDisplayText(item.instructions || titleCaseWords(item.block_type || "") || "")}</p>
    </div>
  `).join("") || `<div class="empty-state">No schedule blocks yet. Session 6 and Session 7 can populate this next.</div>`;

  const calendar = appState.calendar || { events: [], event_count: 0, google_sync_enabled: false };
  const google = appState.googleCalendar || { configured: false, connected: false, calendars: [] };
  byId("calendar-status-pill").textContent = google.connected ? "Google Connected" : google.configured ? "Connect Google" : "Needs Credentials";
  byId("calendar-subcopy").textContent = `${calendar.event_count || 0} calendar-ready events built from appointments and daily schedule blocks.`;
  byId("calendar-connection-status").textContent = google.connected
    ? `Connected${google.calendar_summary ? ` to ${google.calendar_summary}` : google.calendar_id ? ` to ${google.calendar_id}` : ""}`
    : (google.message || "Google Calendar is not connected.");
  byId("calendar-connect-button").disabled = !google.configured || google.connected;
  byId("calendar-disconnect-button").disabled = !google.connected;
  byId("calendar-sync-button").disabled = !google.connected;
  const select = byId("calendar-select");
  const calendars = google.calendars || [];
  select.innerHTML = calendars.length
    ? calendars.map((item) => `<option value="${item.id}" ${item.id === google.calendar_id ? "selected" : ""}>${item.summary}${item.primary ? " (Primary)" : ""}</option>`).join("")
    : `<option value="">No calendars available</option>`;
  select.disabled = !google.connected || calendars.length === 0;
  byId("calendar-list").innerHTML = (calendar.events || []).map((event) => `
    <div class="activity-item">
      <time>${formatTimestamp(event.start_time)}</time>
      <p><strong>${event.title}</strong></p>
      <p>${event.description || event.calendar_name || ""}</p>
    </div>
  `).join("") || `<div class="empty-state">No calendar-ready events yet.</div>`;
  byId("calendar-result").textContent = summarizeCalendarResult(appState.calendarResult);

  byId("engine-query-input").value = byId("engine-query-input").value || sampleEnginePrompt;
  byId("engine-example-list").innerHTML = (appState.engineExamples || []).map((example) => `
    <button class="ghost-button engine-example" data-prompt="${escapeHtml(example)}">${escapeHtml(example)}</button>
  `).join("");
  appState.voicePrompts = (appState.engineExamples || []).slice(0, 6);
  byId("voice-prompt-list").innerHTML = appState.voicePrompts.map((prompt) => `
    <button class="voice-prompt-chip" data-prompt="${escapeHtml(prompt)}">
      <strong>${escapeHtml(prompt)}</strong>
      <span>Tap to speak or drop into the text console</span>
    </button>
  `).join("");
  const engine = appState.engineResult;
  byId("engine-briefing-title").textContent = engine?.brief || "No question asked yet";
  byId("engine-briefing-copy").textContent = engine?.answer || "Ask Toyota OS for your agenda, calls, hot leads, or queue status.";
  byId("engine-actions").innerHTML = (engine?.suggested_actions || []).map((action) => `
    <span class="action-chip">${escapeHtml(action)}</span>
  `).join("");
  byId("engine-action-buttons").innerHTML = (engine?.actions || []).map((action, index) => `
    <button class="solid-button engine-action-button" data-index="${index}">${escapeHtml(action.label || action.type || "Run action")}</button>
  `).join("");
  byId("engine-items").innerHTML = (engine?.items || []).map((item) => {
    const title = item.title || item.full_name || item.task_title || item.vehicle_interest || item.queue_id || "Toyota OS item";
    const meta = formatEngineItemMeta(item);
    const when = item.start_time || item.due_at || item.appointment_at || item.created_at;
    const detail = item.draft_message || item.detail || item.next_action || item.content || item.safety_block_reason || "";
    return `
      <div class="activity-item">
        <time>${when ? escapeHtml(formatTimestamp(when)) : "Toyota OS"}</time>
        <p><strong>${escapeHtml(title)}</strong></p>
        <p>${escapeHtml(meta || detail)}</p>
        ${detail && meta ? `<p>${escapeHtml(detail)}</p>` : ""}
      </div>
    `;
  }).join("") || `<div class="empty-state">No matching Toyota OS records for that question.</div>`;
  byId("engine-query-result").textContent = appState.engineResult
    ? `${appState.engineResult.answer || appState.engineResult.brief || "Toyota OS replied."}${Array.isArray(appState.engineResult.suggested_actions) && appState.engineResult.suggested_actions.length ? `\n\nSuggested next moves: ${appState.engineResult.suggested_actions.join(" · ")}` : ""}`
    : "No engine question has been asked yet.";
  byId("today-summary-grid").innerHTML = (appState.todaySummaryCards || []).map((card) => `
    <article class="summary-tile ${escapeHtml(card.tone || "calm")}">
      <span>${escapeHtml(card.label || "Toyota OS")}</span>
      <strong>${escapeHtml(card.title || "Assistant summary")}</strong>
      <p>${escapeHtml(card.text || "")}</p>
    </article>
  `).join("");

  const orb = byId("voice-toggle-button");
  orb.classList.toggle("listening", !!appState.voiceListening);
  orb.classList.toggle("speaking", !!appState.voiceSpeaking);
  orb.classList.toggle("responding", appState.voiceSignalState === "responding");
  byId("voice-mode-toggles").querySelectorAll(".voice-mode-button").forEach((button) => {
    button.classList.toggle("active", button.dataset.voiceMode === appState.voiceMode);
  });
  byId("conversation-thread-wrap").classList.toggle("today-mode", appState.voiceMode === "today");
  byId("voice-status-pill").textContent = appState.voiceListening
    ? "Listening"
    : appState.voiceSpeaking
      ? "Speaking"
      : appState.voiceSupported
        ? "Voice Standby"
        : "Voice Unavailable";
  byId("voice-status-line").textContent = !appState.voiceSupported
    ? "This browser does not expose speech recognition. You can still type to Toyota OS."
    : appState.voiceListening
      ? "Listening for your next dealership question now."
      : appState.voiceSpeaking
        ? "Toyota OS is reading back your current plan."
        : `${getDayGreeting()}. How may I help you today? Click the orb or press Start Voice to ask Toyota OS what your day looks like.`;
  byId("voice-user-line").textContent = appState.voiceUserLine || "Waiting for your first prompt.";
  byId("voice-agent-line").textContent = appState.voiceAgentLine || `${getDayGreeting()}. I'm ready whenever you are.`;
  byId("voice-start-button").disabled = !appState.voiceSupported || appState.voiceListening;
  byId("voice-stop-button").disabled = !appState.voiceSupported || (!appState.voiceListening && !appState.voiceSpeaking);
  byId("voice-speak-toggle-button").textContent = appState.voiceReplyEnabled ? "Voice Reply On" : "Voice Reply Off";
  byId("conversation-pill").textContent = appState.conversationHistory.length ? `${appState.conversationHistory.length} Turns` : "Live Session";
  byId("conversation-thread").innerHTML = appState.conversationHistory.map(renderConversationEntry).join("") || `<div class="empty-state">Your typed and spoken conversation with Toyota OS will appear here.</div>`;

  document.querySelectorAll(".engine-example").forEach((button) => {
    button.addEventListener("click", async () => {
      byId("engine-query-input").value = button.dataset.prompt;
      byId("engine-query-button").click();
    });
  });

  document.querySelectorAll(".voice-prompt-chip").forEach((button) => {
    button.addEventListener("click", async () => {
      const prompt = button.dataset.prompt;
      byId("engine-query-input").value = prompt;
      appState.voiceUserLine = prompt;
      renderSchedule();
      await runEnginePrompt(prompt, { speak: true });
    });
  });

  document.querySelectorAll(".engine-action-button").forEach((button) => {
    button.addEventListener("click", async () => {
      const action = appState.engineResult?.actions?.[Number(button.dataset.index)];
      if (!action) return;
      await performEngineAction(action);
    });
  });
}

function stopVoiceOutput() {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
  appState.voiceSpeaking = false;
}

function speakAgentReply(text) {
  if (!appState.voiceReplyEnabled || !("speechSynthesis" in window) || !text) {
    return;
  }
  stopVoiceOutput();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1;
  utterance.pitch = 0.95;
  utterance.onstart = () => {
    appState.voiceSpeaking = true;
    appState.voiceSignalState = "responding";
    playUiTone("response");
    renderSchedule();
  };
  utterance.onend = () => {
    appState.voiceSpeaking = false;
    appState.voiceSignalState = "idle";
    playUiTone("complete");
    renderSchedule();
  };
  utterance.onerror = () => {
    appState.voiceSpeaking = false;
    appState.voiceSignalState = "idle";
    renderSchedule();
  };
  window.speechSynthesis.speak(utterance);
}

function setupVoiceRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  appState.voiceSupported = Boolean(SpeechRecognition);
  if (!SpeechRecognition) {
    return;
  }

  speechRecognition = new SpeechRecognition();
  speechRecognition.lang = "en-US";
  speechRecognition.interimResults = true;
  speechRecognition.continuous = false;

  speechRecognition.onstart = () => {
    speechRecognitionActive = true;
    appState.voiceListening = true;
    appState.voiceSignalState = "listening";
    playUiTone("listening");
    renderSchedule();
  };

  speechRecognition.onresult = async (event) => {
    let finalTranscript = "";
    let interimTranscript = "";
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      const transcript = event.results[i][0].transcript.trim();
      if (event.results[i].isFinal) {
        finalTranscript += transcript;
      } else {
        interimTranscript += transcript;
      }
    }
    appState.voiceUserLine = finalTranscript || interimTranscript || appState.voiceUserLine;
    renderSchedule();
    if (finalTranscript) {
      byId("engine-query-input").value = finalTranscript;
      await runEnginePrompt(finalTranscript, { speak: true });
    }
  };

  speechRecognition.onend = () => {
    speechRecognitionActive = false;
    appState.voiceListening = false;
    appState.voiceSignalState = appState.voiceSpeaking ? "responding" : "idle";
    renderSchedule();
  };

  speechRecognition.onerror = () => {
    speechRecognitionActive = false;
    appState.voiceListening = false;
    appState.voiceSignalState = "idle";
    renderSchedule();
  };
}

function startVoiceRecognition() {
  if (!speechRecognition || speechRecognitionActive) {
    return;
  }
  stopVoiceOutput();
  try {
    speechRecognition.start();
  } catch {
    appState.voiceListening = false;
    renderSchedule();
  }
}

function stopVoiceRecognition() {
  if (speechRecognition && speechRecognitionActive) {
    speechRecognition.stop();
  }
  appState.voiceListening = false;
  stopVoiceOutput();
  appState.voiceSignalState = "idle";
  renderSchedule();
}

async function runEnginePrompt(prompt, options = {}) {
  const { speak = false } = options;
  appendConversationEntry(createConversationEntry("user", "You", prompt, {
    kind: detectPromptKind(prompt),
    title: "Prompt"
  }));
  appState.voiceSignalState = "responding";
  const result = await fetchJson("/api/engine/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt })
  });
  result.prompt = prompt;
  appState.engineResult = result;
  appState.todaySummaryCards = buildSummaryCards(result);
  appState.voiceAgentLine = result.answer || result.brief || "Toyota OS is ready.";
  appendConversationEntry(createConversationEntry("agent", "Toyota OS", appState.voiceAgentLine, {
    kind: detectPromptKind(prompt, result),
    title: result.brief || "Toyota OS response",
    payload: result,
    chips: (result.suggested_actions || []).slice(0, 3)
  }));
  playUiTone("response");
  renderSchedule();
  if (result.auto_execute && Array.isArray(result.actions) && result.actions.length === 1) {
    await performEngineAction(result.actions[0]);
  }
  if (speak) {
    speakAgentReply(appState.voiceAgentLine);
  } else {
    appState.voiceSignalState = "idle";
  }
  switchScreen("daily-command");
  return result;
}

async function performEngineAction(action) {
  if (!action?.type) return;

  if (action.type === "open_lead" && action.lead_id) {
    appendConversationEntry(createConversationEntry("system", "System Action", `Opened ${action.lead_id} in Lead Detail.`, {
      kind: "queue_action",
      title: describeActionType(action.type),
      chips: [action.lead_id]
    }));
    appState.selectedLeadId = action.lead_id;
    await loadLeadDetail(action.lead_id);
    renderLeads();
    switchScreen("leads");
    return;
  }

  if (action.type === "filter_queue") {
    appendConversationEntry(createConversationEntry("system", "System Action", `Filtered Approval Queue to ${action.filter || "all"} items.`, {
      kind: "queue_action",
      title: describeActionType(action.type),
      chips: [action.filter || "all"]
    }));
    appState.queueFilter = action.filter || "all";
    renderQueue();
    switchScreen("approval-queue");
    return;
  }

  if (["create_sms_draft", "approve_queue_item", "replay_queue_item", "sync_calendar", "hold_queue_item", "edit_queue_item", "queue_top_texts"].includes(action.type)) {
    const result = await fetchJson("/api/engine/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(action)
    });
    appState.engineResult = {
      ...appState.engineResult,
      action_result: result
    };
    appendConversationEntry(createConversationEntry("system", "System Action", `${action.label || action.type} completed.`, {
      kind: "queue_action",
      title: describeActionType(action.type),
      chips: [result?.queue_id, result?.status, result?.approval_status, result?.safety_check_status].filter(Boolean)
    }));
    await loadAll();
    if (action.type === "sync_calendar") {
      appState.calendarResult = result.result || result;
      switchScreen("daily-command");
      return;
    }
    switchScreen("approval-queue");
    return;
  }
}

function renderAdapter() {
  const adapter = appState.adapter || { notes: [], sample_mapping: {} };
  const emailProvider = appState.emailProvider || { configured: false, message: "Resend is not configured." };
  byId("adapter-status-pill").textContent = formatHumanStatus(adapter.status, "Planned");
  byId("adapter-notes").innerHTML = (adapter.notes || []).map((item) => `
    <div class="activity-item"><p>${item}</p></div>
  `).join("");

  byId("adapter-mapping").innerHTML = Object.entries(adapter.sample_mapping || {}).map(([left, right]) => `
    <div class="activity-item">
      <time>${titleCaseWords(left)}</time>
      <p>${cleanDisplayText(right)}</p>
    </div>
  `).join("");

  byId("adapter-input").value = JSON.stringify(sampleDriveCentricPayload, null, 2);
  byId("adapter-delivery").textContent = summarizeAdapterDelivery(appState.adapterDelivery);
  byId("email-status-pill").textContent = emailProvider.configured ? "Ready" : "Needs Setup";
  byId("email-status-text").textContent = emailProvider.message || "Resend status unavailable.";
  byId("email-from-text").textContent = emailProvider.from_email || "-";
  byId("email-test-input").value = JSON.stringify(sampleResendPayload, null, 2);
  byId("email-result").textContent = summarizeEmailResult(appState.emailResult);
  byId("email-send-button").disabled = !emailProvider.configured;
}

async function loadLeadDetail(leadId) {
  if (appState.leadDetail?.lead?.id !== leadId) {
    appState.paymentQuoteResult = null;
    appState.paymentMatrixResult = null;
    appState.vehicleIntelligenceResult = null;
    appState.paymentDraft = null;
    appState.translationResult = null;
    appState.languageProfileResult = null;
    appState.callIntelligenceResult = null;
    appState.callDraftResult = null;
    appState.callOutcomeResult = null;
    appState.backendMenuCopilot = null;
    appState.routeoneResult = null;
    appState.dealJacketResult = null;
  }
  const detail = await fetchJson(`/api/leads/${leadId}`);
  renderLeadDetail(detail);
  try {
    const intelligence = await fetchJson(`/api/leads/${leadId}/vehicle-intelligence`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    });
    appState.vehicleIntelligenceResult = intelligence;
    const refreshed = await fetchJson(`/api/leads/${leadId}`);
    renderLeadDetail(refreshed);
  } catch (error) {
    byId("vehicle-intelligence-result").textContent = `Vehicle intelligence failed: ${error.message}`;
  }
  if (typeof renderFinanceDesk === "function" && byId("screen-finance-desk")) {
    renderFinanceDesk();
  }
}

async function loadAll() {
  const [missionControl, leads, queue, schedule, calendar, googleCalendar, emailProvider, adapter, engineExamples, vehicleCatalog] = await Promise.all([
    fetchJson("/api/mission-control"),
    fetchJson("/api/leads"),
    fetchJson("/api/queue"),
    fetchJson("/api/schedule"),
    fetchJson("/api/calendar/preview"),
    fetchJson("/api/calendar/google-status"),
    fetchJson("/api/email/status"),
    fetchJson("/api/adapters/drivecentric"),
    fetchJson("/api/engine/examples"),
    fetchJson("/api/catalog/vehicles")
  ]);

  appState.missionControl = missionControl;
  appState.leads = leads;
  appState.queue = queue;
  appState.schedule = schedule;
  appState.calendar = calendar;
  appState.googleCalendar = googleCalendar;
  appState.emailProvider = emailProvider;
  appState.adapter = adapter;
  appState.engineExamples = engineExamples.examples || [];
  appState.vehicleCatalog = vehicleCatalog;
  appState.selectedLeadId = appState.selectedLeadId || leads[0]?.id || null;

  renderSystemStatus();
  renderMissionControl();
  renderQueue();
  renderLeads();
  renderSchedule();
  renderAdapter();
  renderFinanceDesk();
  renderRouteoneBoard();
  renderDealJacketTracker();

  if (appState.selectedLeadId) {
    await loadLeadDetail(appState.selectedLeadId);
  } else {
    renderLeadDetail(null);
  }
}

function wireUi() {
  setMobileNavState(false);

  byId("rail-toggle-button").addEventListener("click", () => {
    setMobileNavState(!appState.mobileNavExpanded);
  });

  document.addEventListener("click", (event) => {
    if (!isMobileLayout() || !appState.mobileNavExpanded) return;
    const rail = byId("side-rail");
    if (!rail?.contains(event.target)) {
      setMobileNavState(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMobileNavIfNeeded();
    }
  });

  window.addEventListener("resize", () => {
    if (isMobileLayout()) {
      setMobileNavState(appState.mobileNavExpanded);
    } else {
      const rail = byId("side-rail");
      const toggle = byId("rail-toggle-button");
      rail.classList.remove("mobile-collapsed", "mobile-expanded");
      toggle.setAttribute("aria-expanded", "false");
      toggle.textContent = "Menu";
    }
  });

  document.querySelectorAll(".rail-link").forEach((button) => {
    button.addEventListener("click", () => switchScreen(button.dataset.screen));
  });

  byId("refresh-button").addEventListener("click", async () => {
    await loadAll();
  });

  byId("focus-queue-button").addEventListener("click", () => {
    switchScreen("approval-queue");
  });

  byId("calendar-export-button").addEventListener("click", async () => {
    const result = await fetchJson("/api/calendar/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    });
    appState.calendarResult = result;
    await loadAll();
    switchScreen("daily-command");
  });

  byId("calendar-connect-button").addEventListener("click", () => {
    window.location.href = "/auth/google-calendar/start";
  });

  byId("calendar-disconnect-button").addEventListener("click", async () => {
    const result = await fetchJson("/api/calendar/google-disconnect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    });
    appState.calendarResult = result;
    await loadAll();
    switchScreen("daily-command");
  });

  byId("calendar-sync-button").addEventListener("click", async () => {
    const result = await fetchJson("/api/calendar/google-sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    });
    appState.calendarResult = result;
    await loadAll();
    switchScreen("daily-command");
  });

  byId("calendar-select").addEventListener("change", async (event) => {
    if (!event.target.value) return;
    const result = await fetchJson("/api/calendar/google-select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ calendar_id: event.target.value })
    });
    appState.calendarResult = result;
    await loadAll();
    switchScreen("daily-command");
  });

  byId("engine-query-button").addEventListener("click", async () => {
    const prompt = byId("engine-query-input").value.trim();
    if (!prompt) {
      byId("engine-query-result").textContent = "Enter a question for Toyota OS first.";
      return;
    }
    try {
      appState.voiceUserLine = prompt;
      await runEnginePrompt(prompt, { speak: false });
    } catch (error) {
      appendConversationEntry(createConversationEntry("system", "System Error", `Engine query failed: ${error.message}`, {
        kind: "queue_action",
        title: "Assistant error"
      }));
      appState.voiceSignalState = "idle";
      byId("engine-query-result").textContent = `Engine query failed: ${error.message}`;
    }
  });

  byId("engine-query-input").addEventListener("keydown", async (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      byId("engine-query-button").click();
    }
  });

  byId("voice-toggle-button").addEventListener("click", () => {
    if (appState.voiceListening) {
      stopVoiceRecognition();
    } else {
      startVoiceRecognition();
    }
  });

  byId("voice-start-button").addEventListener("click", () => {
    startVoiceRecognition();
  });

  byId("voice-stop-button").addEventListener("click", () => {
    stopVoiceRecognition();
  });

  byId("voice-speak-toggle-button").addEventListener("click", () => {
    appState.voiceReplyEnabled = !appState.voiceReplyEnabled;
    if (!appState.voiceReplyEnabled) {
      stopVoiceOutput();
    }
    renderSchedule();
  });

  byId("voice-mode-toggles").addEventListener("click", (event) => {
    const button = event.target.closest(".voice-mode-button");
    if (!button) return;
    appState.voiceMode = button.dataset.voiceMode || "today";
    renderSchedule();
  });


  byId("adapter-preview-button").addEventListener("click", async () => {
    const raw = byId("adapter-input").value;
    try {
      const payload = JSON.parse(raw);
      const preview = await fetchJson("/api/adapters/drivecentric/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      byId("adapter-output").textContent = summarizeAdapterMapping(preview.mapped);
    } catch (error) {
      byId("adapter-output").textContent = `Invalid payload: ${error.message}`;
    }
  });

  byId("adapter-send-button").addEventListener("click", async () => {
    const raw = byId("adapter-input").value;
    try {
      const payload = JSON.parse(raw);
      const result = await fetchJson("/api/adapters/drivecentric/intake", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      appState.adapterDelivery = result.delivery;
      byId("adapter-output").textContent = summarizeAdapterMapping(result.mapped);
      await loadAll();
      switchScreen("adapters");
    } catch (error) {
      byId("adapter-delivery").textContent = `Delivery failed: ${error.message}`;
    }
  });

  byId("email-send-button").addEventListener("click", async () => {
    const raw = byId("email-test-input").value;
    try {
      const payload = JSON.parse(raw);
      const result = await fetchJson("/api/email/send-test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      appState.emailResult = result;
      await loadAll();
      switchScreen("adapters");
    } catch (error) {
      byId("email-result").textContent = `Email send failed: ${error.message}`;
    }
  });

  byId("lead-email-create-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/email-draft`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: byId("lead-email-input").value })
      });
      appState.leadEmailResult = result;
      await loadAll();
      switchScreen("approval-queue");
    } catch (error) {
      byId("lead-email-result").textContent = `Email draft creation failed: ${error.message}`;
    }
  });

  byId("backend-score-input").addEventListener("input", (event) => {
    byId("backend-score-value").textContent = event.target.value;
  });

  byId("backend-save-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    const selectedProducts = Array.from(document.querySelectorAll("#backend-product-grid input:checked")).map((input) => input.value);
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/backend-profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          backend_interest_score: Number(byId("backend-score-input").value || 0),
          backend_value_band: byId("backend-value-band").value,
          backend_products_interest: selectedProducts,
          finance_readiness: byId("backend-finance-readiness").value,
          payment_preference: byId("backend-payment-preference").value.trim(),
          backend_notes: byId("backend-notes-input").value.trim()
        })
      });
      appState.backendProfileResult = result;
      await loadAll();
      switchScreen("leads");
    } catch (error) {
      byId("backend-profile-result").textContent = `Backend profile save failed: ${error.message}`;
    }
  });

  byId("deal-save-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/deal-economics`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sold_at: byId("deal-sold-at").value,
          front_gross: byId("deal-front-gross").value.trim(),
          backend_gross: byId("deal-backend-gross").value.trim(),
          net_profit: byId("deal-net-profit").value.trim(),
          still_name: byId("deal-still-name").value.trim(),
          still_bonus_amount: byId("deal-still-amount").value.trim()
        })
      });
      appState.dealProfileResult = result;
      await loadAll();
      switchScreen("leads");
    } catch (error) {
      byId("deal-profile-result").textContent = `Deal economics save failed: ${error.message}`;
    }
  });

  byId("payment-credit-band").addEventListener("change", (event) => {
    const tiers = appState.vehicleCatalog?.credit_tiers || [];
    const match = tiers.find((tier) => tier.band === event.target.value);
    if (match && !byId("payment-credit-score").value.trim()) {
      byId("payment-apr").value = match.default_apr;
    }
    syncPaymentDraftFromDom();
  });

  paymentDraftFieldIds.forEach((fieldId) => {
    const element = byId(fieldId);
    if (!element) return;
    const eventName = element.tagName === "SELECT" ? "change" : "input";
    element.addEventListener(eventName, () => {
      syncPaymentDraftFromDom();
    });
  });

  byId("payment-save-profile-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/payment-profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          target_monthly_budget: byId("payment-target-monthly").value.trim(),
          target_down_payment: byId("payment-down").value.trim(),
          estimated_credit_band: byId("payment-credit-band").value,
          estimated_credit_score: byId("payment-credit-score").value.trim(),
          estimated_apr: byId("payment-apr").value.trim(),
          payment_term_months: byId("payment-term-months").value
        })
      });
      appState.paymentDraft = getCurrentPaymentDraft();
      appState.paymentQuoteResult = { status: "profile_saved", lead: result.lead };
      await loadLeadDetail(appState.selectedLeadId);
    } catch (error) {
      byId("payment-quote-result").textContent = `Payment profile save failed: ${error.message}`;
    }
  });

  byId("payment-quote-button").addEventListener("click", async () => {
    try {
      appState.paymentDraft = getCurrentPaymentDraft();
      const result = await fetchJson("/api/payment/quote", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          selling_price: byId("payment-selling-price").value.trim(),
          down_payment: byId("payment-down").value.trim(),
          trade_in_credit: byId("payment-trade").value.trim(),
          fees: byId("payment-fees").value.trim() || "85",
          tax_rate: byId("payment-tax-rate").value.trim() || "8.75",
          term_months: byId("payment-term-months").value,
          credit_band: byId("payment-credit-band").value,
          credit_score: byId("payment-credit-score").value.trim(),
          apr: byId("payment-apr").value.trim()
        })
      });
      appState.paymentQuoteResult = result;
      renderLeadDetail(appState.leadDetail);
    } catch (error) {
      byId("payment-quote-result").textContent = `Payment quote failed: ${error.message}`;
    }
  });

  byId("payment-quick-quote-button").addEventListener("click", async () => {
    try {
      appState.paymentDraft = getCurrentPaymentDraft();
      const result = await fetchJson("/api/payment/quick-quotes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          selling_price: byId("payment-selling-price").value.trim(),
          down_payment: byId("payment-down").value.trim(),
          trade_in_credit: byId("payment-trade").value.trim(),
          fees: byId("payment-fees").value.trim() || "85",
          tax_rate: byId("payment-tax-rate").value.trim() || "8.75",
          term_months: byId("payment-term-months").value,
          credit_band: byId("payment-credit-band").value,
          credit_score: byId("payment-credit-score").value.trim(),
          apr: byId("payment-apr").value.trim()
        })
      });
      appState.paymentMatrixResult = result;
      renderLeadDetail(appState.leadDetail);
    } catch (error) {
      byId("payment-quote-result").textContent = `Quick quote build failed: ${error.message}`;
    }
  });

  document.querySelectorAll(".quote-chip").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.field === "term") {
        byId("payment-term-months").value = button.dataset.value;
      }
      if (button.dataset.field === "down") {
        byId("payment-down").value = button.dataset.value;
      }
      syncPaymentDraftFromDom();
    });
  });

  byId("vehicle-profile-save-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/vehicle-profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          desired_make: byId("vehicle-make-input").value.trim(),
          desired_model: byId("vehicle-model-input").value.trim(),
          desired_trim: byId("vehicle-trim-input").value.trim(),
          desired_year: byId("vehicle-year-input").value.trim(),
          desired_powertrain: byId("vehicle-powertrain-input").value.trim(),
          desired_body_style: byId("vehicle-body-style-input").value.trim(),
          vehicle_match_confidence: 0.9
        })
      });
      appState.vehicleIntelligenceResult = result;
      await loadLeadDetail(appState.selectedLeadId);
    } catch (error) {
      byId("vehicle-intelligence-result").textContent = `Vehicle profile save failed: ${error.message}`;
    }
  });

  byId("language-save-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/language-profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          preferred_language: byId("language-preference-select").value
        })
      });
      appState.languageProfileResult = result;
      await loadLeadDetail(appState.selectedLeadId);
    } catch (error) {
      byId("translation-result").textContent = `Language save failed: ${error.message}`;
    }
  });

  async function runCallIntelligence(transcript, emptyMessage, failurePrefix) {
    if (!appState.selectedLeadId) return null;
    const normalizedTranscript = String(transcript || "").trim();
    if (!normalizedTranscript) {
      byId("call-intelligence-result").textContent = emptyMessage;
      return null;
    }
    byId("call-transcript-input").value = normalizedTranscript;
    byId("call-intelligence-result").textContent = "Toyota OS is analyzing the call now.";
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/call-intelligence`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transcript: normalizedTranscript })
      });
      appState.callIntelligenceResult = {
        ...result,
        transcript: normalizedTranscript
      };
      await loadLeadDetail(appState.selectedLeadId);
      return result;
    } catch (error) {
      byId("call-intelligence-result").textContent = `${failurePrefix}: ${error.message}`;
      return null;
    }
  }

  byId("call-analysis-button").addEventListener("click", async () => {
    await runCallIntelligence(
      byId("call-transcript-input").value.trim(),
      "Paste a call transcript first, or use Analyze Latest Call.",
      "Call intelligence failed"
    );
  });

  byId("call-analysis-latest-button").addEventListener("click", async () => {
    await runCallIntelligence(
      getLatestCallSource(appState.leadDetail) || appState.leadDetail?.call_intelligence?.latest_transcript || "",
      "Toyota OS could not find a recent call transcript yet.",
      "Latest call analysis failed"
    );
  });

  byId("call-script-button").addEventListener("click", async () => {
    const result = await runCallIntelligence(
      byId("call-transcript-input").value.trim() || getLatestCallSource(appState.leadDetail) || appState.leadDetail?.call_intelligence?.latest_transcript || "",
      "Toyota OS needs a call transcript before it can build the next call script.",
      "Next call script failed"
    );
    if (result) {
      byId("call-script-output").textContent = cleanDisplayText(result.analysis?.call_script || "", {
        leadName: result.lead?.full_name?.trim() || "there",
        userName: "Jack"
      }) || "Toyota OS will build the next call script here.";
    }
  });

  byId("call-script-queue-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    let script = getCallScriptText(appState.leadDetail);
    if (!script.trim()) {
      const result = await runCallIntelligence(
        byId("call-transcript-input").value.trim() || getLatestCallSource(appState.leadDetail) || appState.leadDetail?.call_intelligence?.latest_transcript || "",
        "Toyota OS needs a call transcript before it can queue the next call script.",
        "Queueing the call script failed"
      );
      script = cleanDisplayText(result?.analysis?.call_script || "", {
        leadName: result?.lead?.full_name?.trim() || appState.leadDetail?.lead?.full_name?.trim() || "there",
        userName: "Jack"
      });
    }
    if (!script.trim()) {
      byId("call-draft-result").textContent = "Toyota OS still needs a usable call script before it can queue a follow-up draft.";
      return;
    }
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/call-script-draft`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: script,
          channel: byId("call-draft-channel").value
        })
      });
      appState.callDraftResult = result;
      await loadAll();
      await loadLeadDetail(appState.selectedLeadId);
      switchScreen("approval-queue");
    } catch (error) {
      appState.callDraftResult = { error: error.message };
      byId("call-draft-result").textContent = summarizeCallDraftResult(appState.callDraftResult);
    }
  });

  byId("call-outcome-save-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const result = await fetchJson(`/api/leads/${appState.selectedLeadId}/call-outcome`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          call_outcome: byId("call-outcome-select").value,
          notes: byId("call-outcome-notes").value.trim()
        })
      });
      appState.callOutcomeResult = result;
      await loadAll();
      await loadLeadDetail(appState.selectedLeadId);
      switchScreen("leads");
    } catch (error) {
      appState.callOutcomeResult = { error: error.message };
      byId("call-outcome-result").textContent = summarizeCallOutcomeResult(appState.callOutcomeResult);
    }
  });

  byId("translate-button").addEventListener("click", async () => {
    try {
      const text = byId("translation-input").value.trim();
      if (!text) {
        byId("translation-result").textContent = "Type something to translate first.";
        return;
      }
      const result = await fetchJson("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          source_language: byId("translate-source-language").value,
          target_language: byId("translate-target-language").value
        })
      });
      appState.translationResult = {
        ...result,
        source_text: text
      };
      renderLeadDetail(appState.leadDetail);
    } catch (error) {
      byId("translation-result").textContent = `Translation failed: ${error.message}`;
    }
  });

  byId("translate-latest-draft-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const sourceText = getLatestDraftSource(appState.leadDetail);
      if (!sourceText) {
        byId("translation-result").textContent = "Toyota OS could not find a recent draft for this lead yet.";
        return;
      }
      const result = await fetchJson("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: sourceText,
          source_language: "English",
          target_language: "Spanish"
        })
      });
      byId("translation-input").value = sourceText;
      appState.translationResult = {
        ...result,
        source_text: sourceText,
      };
      renderLeadDetail(appState.leadDetail);
    } catch (error) {
      byId("translation-result").textContent = `Latest draft translation failed: ${error.message}`;
    }
  });

  byId("translate-latest-inbound-button").addEventListener("click", async () => {
    if (!appState.selectedLeadId) return;
    try {
      const sourceText = getLatestInboundSource(appState.leadDetail);
      if (!sourceText) {
        byId("translation-result").textContent = "Toyota OS could not find a recent customer message for this lead yet.";
        return;
      }
      const result = await fetchJson("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: sourceText,
          source_language: "Spanish",
          target_language: "English"
        })
      });
      appState.translationResult = {
        ...result,
        source_text: sourceText,
      };
      renderLeadDetail(appState.leadDetail);
    } catch (error) {
      byId("translation-result").textContent = `Customer translation failed: ${error.message}`;
    }
  });

  byId("translate-swap-button").addEventListener("click", () => {
    const source = byId("translate-source-language");
    const target = byId("translate-target-language");
    const oldSource = source.value;
    source.value = target.value;
    target.value = oldSource;
    if (appState.translationResult?.translated_text) {
      byId("translation-input").value = appState.translationResult.translated_text;
      appState.translationResult = null;
      byId("translation-result").textContent = "Translation direction swapped. Toyota OS copied the last translation back into the input box.";
    }
  });

}

setupVoiceRecognition();
wireUi();
switchScreen(window.location.hash.replace("#", "") || "mission-control");
loadAll().catch((error) => {
  byId("screen-subcopy").textContent = `UI failed to load live data: ${error.message}`;
});
