# Migration readiness checklist

Source snapshot: `5dd8f8ee3950973f47d8cc944d7e08f2f15aeb36`. Original repository remains authoritative for historical capture. No production cutover or duplicate schedules.

- [x] Collector directory audited against source snapshot; Savills intentionally differs (destination uses status-based SourceResult and non-authoritative snapshot). Validate compatibility before changing.
- [x] Transfer history_database, historical_corpus, historical_evidence, history_v2 and property_intelligence with exact blob hashes.
- [ ] Audit remaining application, web platform, tests and configuration paths.
- [ ] Inventory and verify historical evidence and mutable data storage; preserve original and establish free durable storage before cutover.
- [ ] Repair live collector checkpoint regression; verify Savills December 8–9 and other missing catalogues against source.
- [ ] Test accounts, billing in test mode, paid reports, publication and rollback.
- [ ] Switch production only after all checks pass; keep original repository and single collector owner.
