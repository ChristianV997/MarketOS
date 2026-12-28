/**
 * What `POST /api/consulting-research/proposal-draft` refuses, for mock backends.
 * Mirrors `api/routes/consulting_research.py` and `services/consulting_offers/schemas.py`;
 * tests/identity/test_flagship_workflow.py runs the same cases against the real route.
 */
import { CONSULTING_OFFERS, PROPOSAL_CURRENCIES } from "../../src/features/consulting-research-surface/contracts/liveResearchReport.ts";

const FIELDS = new Set([
  "request_version", "workspace_id", "client_id", "client_objective", "geography", "language", "scope",
  "offering_kind", "selected_offer_ids", "selected_deliverables", "pricing_currency", "evidence", "assumptions",
  "conflicts", "missing_information", "linked_component_report_ids", "optional_upsell_offer_ids", "economics", "research",
]);
const RESEARCH_FIELDS = new Set(["query", "candidate_id", "geography", "language", "category", "buyer_context", "economics"]);
const OFFER_IDS = new Set(CONSULTING_OFFERS.map((offer) => offer.id));

const text = (value) => typeof value === "string" && value.trim() !== "" && value.length <= 512;
const rejected = (reason) => ({ code: "proposal_rejected", reason });

/** The `detail` of the 422 the route would send, or null when it accepts the body. */
export function proposalRequestRefusal(body) {
  if (!body || typeof body !== "object" || body.request_version !== "consulting-proposal-draft-request-v1"
    || Object.keys(body).some((key) => !FIELDS.has(key))) return "invalid_research_request";
  if (body.research != null && (Object.keys(body.research).some((key) => !RESEARCH_FIELDS.has(key)) || !text(body.research.query))) {
    return "invalid_research_request";
  }
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(body.client_id ?? "")) return rejected("invalid_client_id");
  for (const field of ["client_objective", "geography", "language", "scope"]) {
    if (!text(body[field])) return rejected(`invalid_${field}`);
  }
  if (!Array.isArray(body.selected_offer_ids) || !body.selected_offer_ids.length
    || body.selected_offer_ids.some((id) => !OFFER_IDS.has(id))) return rejected("invalid_selected_offer");
  if ("pricing_currency" in body && !PROPOSAL_CURRENCIES.includes(String(body.pricing_currency).toUpperCase())) {
    return rejected("invalid_pricing_currency");
  }
  return null;
}
