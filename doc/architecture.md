# System Architecture

SIGNAL is composed of a Django REST API backed by PostgreSQL and a React/TypeScript Progressive Web App (PWA) backed by IndexedDB (Dexie).

## High-Level Data Flow

```text
+--------------------------+          HTTP / JSON          +-----------------------------+
|   Frontend (React PWA)   | <---------------------------> |  Backend (Django REST API)  |
|                          |                               |                             |
|  - CreatePostForm        |   GET/POST /api/posts/        |  - posts app                |
|  - PostFeed / FilterBar  |   POST     /api/posts/sync/   |  - locations app            |
|  - AIReportPanel         |   GET      /api/ai-report/    |  - services/ai_report.py    |
|  - Dexie (IndexedDB)     |   GET/POST /api/locations/*   |    - MiniLM embeddings      |
|  - Service Worker        |                               |    - Groq chat completions  |
+--------------------------+                               +--------------+--------------+
                                                                          |
                                                                          v
                                                           +-----------------------------+
                                                           |         PostgreSQL          |
                                                           |  City, Area, Post tables    |
                                                           +-----------------------------+
```

## Backend Data Models

### `locations.City`

Represents a Polish city imported from the GUS TERYT register.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | AutoField | Primary key |
| `name` | CharField(120) | Display name (e.g., `Warszawa`, `Kraków`) |
| `teryt_id` | CharField(20) | Unique GUS TERYT identifier |
| `voivodeship` | CharField(100) | Voivodeship name (optional) |
| `normalized_name` | CharField(120) | Indexed, accent-stripped lowercase name for search |

### `locations.Area`

Represents a district, neighbourhood, quarter, or suburb belonging to a `City`.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | AutoField | Primary key |
| `city` | ForeignKey(`City`) | Parent city (`CASCADE`) |
| `name` | CharField(120) | Display name (e.g., `Mokotów`, `Stare Miasto`) |
| `normalized_name` | CharField(120) | Indexed normalized name; unique per `(city, normalized_name)` |
| `source` | CharField(20) | `teryt`, `osm`, `prng`, or `user` |
| `source_id` | CharField(64) | External source identifier (optional) |
| `is_verified` | BooleanField | `True` for imported official/map data; `False` for user suggestions |

### `posts.Post`

Represents a single community crisis report.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | UUIDField | Primary key; defaults to `uuid4`, editable to support client-generated UUIDs for offline sync |
| `city` | ForeignKey(`City`) | Target city (`PROTECT`) |
| `area` | ForeignKey(`Area`) | Optional local area (`PROTECT`, nullable); validated to belong to `city` |
| `category` | CharField(30) | One of `heating`, `electricity`, `water`, `transport`, `weather`, `safety`, `other` |
| `description` | CharField(300) | Short report text (non-blank) |
| `created_at` | DateTimeField | Indexed timestamp; default ordering is `-created_at` (newest first) |

## Offline-First Frontend and Synchronization

The frontend is designed to remain usable during network outages:

1. **Local Storage (`signalDb`)**: Dexie manages four IndexedDB tables: `posts`, `cities`, `areas`, and `aiReports`.
2. **Optimistic Local Creation**: When a user submits a report, `createLocalPost` generates a client-side UUID (`crypto.randomUUID()`), stores the post in IndexedDB with `sync_status: 'pending'`, and displays it immediately in the feed.
3. **Batch Synchronization (`syncService`)**: When connectivity is available, `syncPendingPosts` sends pending reports to `POST /api/posts/sync/` in batches of up to 100 items (`MAX_SYNC_BATCH_SIZE`). Concurrent sync calls share a single in-flight promise.
4. **Idempotent Merging**: `getMergedPosts` merges local IndexedDB posts with server responses by UUID. Server records take precedence as `synced`, while unsynced local reports remain visible with a pending indicator until confirmed.
5. **Cached AI Overviews**: Generated AI situation reports are cached in IndexedDB (`aiReports`). When offline, `AIReportPanel` displays the most recent cached overview with a timestamped warning banner.
