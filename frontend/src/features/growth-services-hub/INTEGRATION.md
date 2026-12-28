# Growth services report: integration notes

`ServiceResultVisualizer` turns an `/api/services/*` response into a report with the server's verdict,
warnings, charts and fields, and exports it as Markdown or JSON. It computes nothing: every value is the
server's own, and a run without a verdict says so.

It has no forms and no route. The eight forms in `frontend/src/pages/Services.tsx` (`/services`) show it
above the raw response, one panel per service from `resultPanels`.
