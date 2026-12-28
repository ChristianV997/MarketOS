# Growth Services Hub — Integration Notes

Standalone, Stitch-aligned feature module covering:
- Digital Products (`POST /api/services/digital-product`)
- Sales Automation (`POST /api/services/sales-automation`)
- Profit Stack Advisor (`POST /api/services/profit-stack-advisor`)
- Customer Intelligence (`POST /api/services/customer-intelligence`)
- E-commerce Operator (`POST /api/services/ecommerce-operator`, locked to `live_action: false`)

To avoid overlapping open PR #612 (`frontend/src/pages/Services.tsx`), this PR ships the tested feature module and Stitch canvas screen (`screens/growth-services-hub/GrowthServicesHub.html`). After #612 merges, mount `<GrowthServicesHub />` inside `Services.tsx`.
