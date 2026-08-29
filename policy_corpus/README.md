# Policy Document Corpus

Drop government policy documents here, organized by sector folder:

    policy_corpus/
    ├── energy/
    │   └── union_budget_2026_energy_chapter.pdf
    ├── it_services/
    │   └── pib_release_digital_india_2026.pdf
    ├── banking/
    ├── infrastructure/
    └── pharma/

Good sources for these documents:
- Union Budget PDFs: indiabudget.gov.in
- PIB press releases: pib.gov.in (filter by ministry)
- Ministry-specific annual reports (each ministry's official site)
- RBI monetary policy statements (for the banking sector): rbi.org.in

Folder names must match the sector keys in config/sectors.yaml
(energy, it_services, banking, infrastructure, pharma) - the ingestion
script tags each document by the folder it's in.

After adding files, run:
    python data/ingest_policy_docs.py
