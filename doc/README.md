# SIGNAL Documentation

SIGNAL is an offline-first community crisis reporting and situation intelligence platform built for BEST Hacking League 2026. Residents submit short, categorized reports about local disruptions (heating, electricity, water, transport, weather, safety, or other) scoped to Polish cities and local areas. The backend groups semantically similar reports into candidate incidents using multilingual sentence embeddings and generates concise, unverified situation overviews via Groq.

## Documentation Index

- [Architecture](architecture.md) — High-level system design, database schema, location hierarchy, and offline-first synchronization.
- [API Reference](api.md) — REST endpoints for community posts, batch sync, location autocomplete, and AI situation reports.
- [AI Pipeline](ai-pipeline.md) — Multilingual semantic clustering, similarity thresholds, Groq LLM summarization, and deterministic fallbacks.
- [Setup and Development](setup-and-development.md) — Prerequisites, environment configuration, database seeding, and testing.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3.13, Django 6.1, Django REST Framework 3.18, PostgreSQL (`psycopg`) |
| AI / NLP | `sentence-transformers` (`paraphrase-multilingual-MiniLM-L12-v2`), Groq API (`openai/gpt-oss-20b`) |
| Frontend | React 19, TypeScript 6, Vite 8, Dexie (IndexedDB), Service Worker / PWA |
| Location Data | GUS TERYT (cities), OpenStreetMap / PRNG / user suggestions (areas) |

## Repository Structure

```text
signal/
├── backend/
│   ├── config/          # Django project settings, root URL routing, ASGI/WSGI
│   ├── locations/       # City and Area models, autocomplete API, TERYT/OSM/PRNG importers
│   ├── posts/           # Post model, REST API, batch sync, AI report service, seed command
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── public/          # PWA manifest, service worker, static icons
│   └── src/
│       ├── api/         # Typed HTTP clients (posts, locations, aiReport)
│       ├── components/  # UI panels (AIReportPanel, PostFeed, CreatePostForm, FilterBar, etc.)
│       ├── db/          # Dexie IndexedDB schema (signalDb)
│       ├── hooks/       # Network status detection
│       ├── pages/       # HomePage layout
│       ├── services/    # Offline queue and batch synchronization (syncService)
│       └── types/       # Shared TypeScript interfaces
└── doc/                 # Project documentation
```
