# TraceWise Frontend Guide

This document explains the frontend architecture, technologies, API integration, and major UI components used in TraceWise.

The frontend is responsible for presenting cloud reliability data, allowing users to explore services and telemetry, and providing an interface for incident investigation.

It does not independently determine anomalies or root causes. Those operations belong to the backend.

## 1. Frontend technology stack

| Technology | Purpose |
|---|---|
| React | Component-based user interface |
| TypeScript | Static typing for components and application data |
| Vite | Development server and build tooling |
| Tailwind CSS v4 | Utility-based styling |
| React Router | Page navigation |
| Axios | HTTP communication with the backend |
| Recharts | Telemetry charts and visualizations |
| Lucide React | Interface icons |

### Why this stack?

- React makes it possible to divide the dashboard into reusable components.
- TypeScript catches many data-shape and type errors during development.
- Vite provides a fast development environment and production build.
- Axios centralizes HTTP requests and authentication headers.
- Recharts provides visual representations of time-series telemetry.
- React Router supports navigation between application sections.

## 2. Frontend project structure

The frontend lives in the `frontend/` directory.

The main application code is inside `frontend/src/`.

The structure is organized around application entry points, reusable components, pages, and API communication.

```text
frontend/
├── public/
├── src/
│   ├── components/
│   │   ├── AuthGate
│   │   ├── HealthConnection
│   │   └── ...
│   ├── pages/
│   │   └── ...
│   ├── api.ts
│   ├── App.tsx
│   ├── index.css
│   └── main.tsx
├── .env.local
├── package.json
├── tsconfig.json
└── vite.config.ts
```

The tree above is a conceptual overview. Some components and pages may be organized differently in the actual repository.

### Important files

**`main.tsx`**

The frontend entry point. It mounts the React application.

**`App.tsx`**

The main application component. It coordinates the dashboard layout, navigation, and page rendering.

**`api.ts`**

Contains the shared Axios configuration, API authentication handling, and functions used to communicate with backend endpoints.

**`index.css`**

Contains global styling and the application's visual foundation.

**`vite.config.ts`**

Configures Vite and the frontend build plugins.

## 3. Application architecture

TraceWise follows a frontend-to-backend API architecture.

```text
User
 |
 v
React Application
 |
 +--> Dashboard components
 |
 +--> Page components
 |
 +--> Investigation workspace
 |
 v
API client (Axios)
 |
 | HTTP requests
 | X-API-Key
 v
FastAPI backend
 |
 +--> Authentication and authorization
 |
 +--> API routers
 |
 +--> Business logic services
 |
 +--> SQLAlchemy
 |
 v
PostgreSQL
```

### Responsibility boundaries

| Layer | Responsibility |
|---|---|
| React components | Display data and handle user interaction |
| API client | Send HTTP requests and handle authentication headers |
| FastAPI routers | Validate requests and coordinate API operations |
| Backend services | Execute business logic |
| SQLAlchemy models | Represent database entities |
| PostgreSQL | Persist application data |

The frontend should not duplicate backend business logic.

For example, anomaly detection belongs to the backend. The frontend displays the detected anomalies and provides filtering and exploration functionality.

## 4. API configuration and authentication

The frontend uses an environment variable to configure the backend API base URL.

Example `.env.local`:

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

The shared Axios client is configured to communicate with this base URL.

### API key authentication

TraceWise uses an API key to authenticate frontend requests.

The authentication flow is:

1. The user enters an API key.
2. The frontend verifies it by making an authenticated request.
3. The API client attaches the key using the `X-API-Key` header.
4. The backend validates the key and its permissions.
5. The frontend displays the authenticated dashboard if verification succeeds.

The API key is held in JavaScript memory rather than browser local storage.

Disconnecting clears the key from the frontend API client and returns the user to the authentication screen.

**Security considerations:**
- Never commit real API keys to Git.
- Never expose private API keys in source code.
- Never rely on frontend checks for tenant isolation.
- The backend remains responsible for validating API scopes and resource access.
- Frontend environment variables prefixed with `VITE_` are exposed to browser code and must not contain secrets.

## 5. Dashboard sections

The dashboard integrates live data from the backend.

### Overview

Displays high-level workspace information:

- Registered services.
- Active incidents.
- Detected anomalies.
- Telemetry activity.

The overview combines data from multiple backend endpoints.

### Services

Displays registered services and their environment information.

Service data comes from:

```http
GET /api/v1/services
```

The backend applies organization and environment authorization before returning results.

### Telemetry

Displays stored logs, metrics, and traces.

The frontend supports time-range selection and service-based querying.

Backend endpoints:

```http
GET /api/v1/telemetry/logs
GET /api/v1/telemetry/metrics
GET /api/v1/telemetry/traces
```

The telemetry page includes:
- Log records.
- Metric records.
- Trace records.
- Time-range selection.
- Telemetry charts.
- Recent log activity.
- Record totals.

The chart visualizes the records returned by the API. It should not be interpreted as a complete historical aggregation when the query is limited by pagination.

### Anomalies

Displays anomalies detected by the backend statistical detector.

The interface supports filtering and exploration of anomaly records.

The backend remains responsible for:
- Metric baselines.
- Z-score calculation.
- Severity assignment.
- Anomaly persistence.

### Incidents

Displays correlated incidents and their lifecycle status.

Users can select an incident to open its investigation workspace.

The incident name and the investigation navigation affordance should lead to the same investigation.

### Dependencies

Displays service relationships and supports dependency creation and deletion.

The frontend communicates with the dependency API rather than maintaining an independent topology.

## 6. Incident investigation workspace

The investigation workspace is one of the central TraceWise frontend features.

It brings together information from multiple backend endpoints so that users can understand an incident.

It includes:

**Incident details**

Displays the incident's identity, severity, description, and lifecycle status.

**Investigation timeline**

Displays chronological events associated with the incident, including anomaly evidence and incident creation.

**Root-cause candidates**

Displays ranked services with their heuristic scores, contributing factors, and explanations.

**Evidence**

Distinguishes direct anomaly evidence from contextual evidence.

**Dependency context**

Shows relevant service relationships that may help explain the incident.

**Lifecycle history**

Displays recorded incident lifecycle changes, such as acknowledgement, investigation, resolution, reopening, and closure.

### Important interpretation rule

A root-cause candidate is a hypothesis, not confirmed causation.

The frontend should preserve the distinction between:
- Observed telemetry and anomaly evidence.
- Context obtained from the dependency graph.
- Backend-generated candidate rankings.
- Confirmed operational conclusions, if later supported by additional evidence.

The ranking score is a deterministic heuristic, not a calibrated probability.

## 7. React state and data fetching

React state controls interactive parts of the dashboard.

Examples include:
- The currently selected page.
- The selected incident.
- The selected service.
- The chosen telemetry time range.
- Loading and error states.
- Data returned by backend requests.

### Typical data-fetching lifecycle

```text
Component mounts
      |
      v
Start API request
      |
      v
Show loading state
      |
      v
Receive response
      |
      +---- Success ----> Update component state
      |
      +---- Failure ----> Display error state
      |
      v
Render current data
```

### Why loading and error states matter

A backend request is asynchronous. The frontend must not assume that data is available immediately.

A good component should distinguish:

- Loading: the request is still running.
- Success: data was returned.
- Empty: the request succeeded but returned no records.
- Error: the request failed.

An empty telemetry result does not automatically indicate a backend failure. It may simply mean no records exist for the selected service and time range.

### Avoiding stale requests

When a user changes the selected incident or service, an earlier request may finish after a newer request.

The frontend should avoid allowing outdated responses to overwrite the latest selection.

Request cancellation or request identity checks can help prevent this.

## 8. Charts and telemetry visualization

TraceWise uses Recharts for telemetry visualization.

Charts transform backend records into visual representations that make patterns easier to inspect.

Important concepts:

- The X-axis represents time.
- The Y-axis represents a metric value or event count.
- Time-range selection controls which records are queried.
- The selected service determines the telemetry source.
- Missing data should not be silently replaced with fabricated values.

A chart should communicate the actual scope of its data. For example, a chart built from a limited page of returned records is not necessarily a complete historical aggregation.

## 9. Frontend development workflow

Open a terminal and navigate to the frontend:

```cmd
cd /d C:\Users\HP\Desktop\Projects\TraceWise\frontend
```

Install dependencies when needed:

```cmd
npm install
```

Start the development server:

```cmd
npm run dev
```

The local frontend is available at:

```text
http://localhost:5173/
```

Run a production build:

```cmd
npm run build
```

The production build checks TypeScript and frontend bundling according to the configured build scripts.

## 10. Frontend and backend development together

For local development, both applications should be running.

**Terminal 1 — Backend**

```cmd
cd /d C:\Users\HP\Desktop\Projects\TraceWise\backend
.venv\Scripts\activate.bat
uvicorn app.main:app --reload
```

**Terminal 2 — Frontend**

```cmd
cd /d C:\Users\HP\Desktop\Projects\TraceWise\frontend
npm run dev
```

The frontend communicates with the backend using the API base URL configured in `.env.local`.

The backend must allow the frontend development origin through its CORS configuration.

## 11. Current limitations and future improvements

The current frontend is an operational dashboard integrated with the implemented backend APIs.

Potential improvements include:

- More comprehensive telemetry aggregation.
- Better handling of large telemetry datasets.
- More advanced filtering and search.
- Improved chart interactions.
- More detailed investigation evidence exploration.
- Workspace and user management.
- Production-grade session and authentication management.
- Responsive layout improvements.
- Accessibility improvements.
- Automated frontend tests.

Visual redesign and additional styling refinements should follow functional and end-to-end validation rather than interrupting implementation.

## 12. Concepts to understand before extending the frontend

1. What is a React component?
2. What is the difference between props and state?
3. Why does React re-render components?
4. What is an asynchronous HTTP request?
5. What is the difference between `GET`, `POST`, and `DELETE`?
6. What does Axios provide over the browser's basic `fetch` API?
7. What is CORS, and why does local development need it?
8. Why should an API key not be stored in local storage by default?
9. Why must backend authorization remain authoritative?
10. What is the difference between loading, empty, and error states?
11. Why can asynchronous requests produce stale data?
12. Why should charts accurately represent the scope of queried data?

## 13. Recommended learning approach

When modifying a frontend feature:

1. Identify the page or component responsible for it.
2. Trace where its data comes from.
3. Inspect the corresponding API function in `api.ts`.
4. Identify the backend endpoint and response schema.
5. Understand the component's state and props.
6. Make one focused change at a time.
7. Test the interaction in the browser.
8. Run `npm run build`.
9. Verify that the backend still returns the expected data.

The goal is to understand the complete request flow—from a user interaction in React to the API, backend business logic, database, and response rendered in the UI.

