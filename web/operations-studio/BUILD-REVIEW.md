# Review plan
Audience: prospective B2B client who wants a complete demo of a workflow system. This is a local, fictional production-order workspace, not a hosted CRM or real dispatch system.

Acceptance:
- Main priority: visibly see actionable workload and understand the blocked relationship between orders. Board and registry agree; KPIs/analytics derive from same data.
- Check full cycle: prerequisite completes; dependent becomes available; downstream starts; prerequisite cannot reopen while dependent started. Edit, create/import validation, cancel and persist. No external writes or requests.
- Separate demo reference date from real today; overdue is a defined formula; no fabricated live metrics. Filter and status changes consistent.
- Raw injected strings escaped; validate graph cycles, nonexistent IDs, statuses, due formats and limits; invalid import keeps workspace intact. CSV spreadsheet formula defense.
- Responsive 320, 390, 768, 1024, 1440 widths; visual inspect desktop, mobile, dense edit/analytics; keyboard flows and focus on dialogs, Escape and skip; no body overflow; no console/page exceptions or unrelated network.
- Record actual unit and browser assertions, cold resource bytes and navigation timing as local-browser measurement. No production service, no physical-phone or broad accessibility certification.

## Observed final result

- **PASS** 31/31 isolated domain tests, including malformed JSON, duplicate IDs, missing references, invalid timestamps, cycle, an end-to-end prerequisite chain and reopening rule, safe CSV formulas, 160 legal graph transitions and empty dataset.
- **PASS** 113/113 browser assertions in final run: genuine local HTTP requests, real Chromium pointer drag and drop, disabled invalid stage, real file download and import preview/confirm/cancel, persisted data/reload, injection string escaped, touch events at 390px, metrics, and keyboard focus. Browser report has zero page errors, console errors, failed or unexpected external requests.
- **PASS** 320, 390, 768, 1024, 1280 and 1440 widths; board, registry, analytics, dialogs checked. Initially observed 320px registry overflow from absolutely positioned visually hidden content; fixed with positioned scroll container, and final width assertion passed. Mobile compact filters and explicit data button added after visual review. Registry contains its own horizontal table scroll with helper text.
- **PASS** Visual review: actual 1280 board screenshot shows readable hierarchy, four independent workflow columns, clear blocked badge, warning accents, original dark-green/lime system. Actual 320 and 390 screenshots show navigable top bar, explicit Data button and first board card; analytics and modal fit without page overflow. Data modal tested at all non-desktop width fixtures. Screenshots are actual browser views, not painted UI.
- **PASS** Cold-load sample: 172,372 resource-transfer bytes plus 11,327 document-transfer bytes = 183,699 B (8 resources + document, uncompressed local HTTP including reported overhead). DCL 138–560 ms across six fresh browser contexts under shared cloud load. This is not a WAN or physical-device performance result.
- **PASS** Portfolio image `preview.webp`: actual final 1280×832 board capture downsampled to 1000×650 (no composition or synthetic text). Also actual phone-sized board and analytics previews.
- **Not tested:** physical Android/iOS device, production server/auth/database, shared multiuser state, exhaustive assistive technology or physical network speed. Public publication and source-byte verification are separate integration tasks.
