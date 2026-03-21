---
description: TypeScript/React frontend code style and patterns
globs: frontend/**
---

# TypeScript Frontend Rules

- Strict mode. No `any` types — use proper interfaces from `src/types/`.
- Functional components only. No class components.
- Custom hooks for all data fetching (`useRecipes`, `useSearch`, `useAuth`).
- Zustand for global state (auth, WebSocket connection, notifications).
- React Query (`@tanstack/react-query`) for server state + cache.
- Tailwind utility classes. No inline styles. No CSS modules unless truly necessary.
- Handle loading, error, and empty states on every data-fetching component.
- Do NOT write frontend components >300 lines. Split them.
- No `console.log` in production code.

## Environment Variables (Vite)

Vite only exposes vars prefixed with `VITE_` to the browser bundle. Read them via `import.meta.env`.

```typescript
// src/api/config.ts — single source of truth for all env vars
export const config = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000",
  wsBaseUrl:  import.meta.env.VITE_WS_BASE_URL  ?? "ws://localhost:8000",
} as const;
```

Required vars (set in `.env` at project root):
```env
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_BASE_URL=ws://localhost:8000
```

**Never** access `import.meta.env.VITE_*` directly in components — always import from `src/api/config.ts`.

## UI Component Library (21st.dev + shadcn/ui)

Install shared deps once: `npm install framer-motion lucide-react usehooks-ts`

| Component | `npx shadcn@latest add <url>` | Usage |
|---|---|---|
| Animated Glowing Search Bar | `https://21st.dev/r/minhxthanh/animated-glowing-search-bar` | `Dashboard.tsx` — wire `onChange` to `useRecipeSearch()` |
| Focus Cards | `https://21st.dev/r/aceternity/focus-cards` | `RecipeGrid.tsx` — map `recipe[]` to `{title, src, href}`; add `badge="✨ AI"` when `is_ai_generated` |
| Interactive Accordion | `https://21st.dev/r/jatin-yadav05/interactive-accordion` | `RecipeDetail.tsx` — sections: Ingredients / Instructions / Nutrition / Tips |
| Input With Tags | `https://21st.dev/r/chetanverma16/input-with-tags` | `RecipeForm.tsx` (tags) + `FilterPanel.tsx` (ingredient inclusion/exclusion) |
| Expandable Tabs | `https://21st.dev/r/victorwelander/expandable-tabs` | `Dashboard.tsx` — tab indices: `0=All, 1=Favorites, 2=ToTry, 3=MadeBefore, [sep], 5=SharedWithMe` |

"Shared With Me" tab badge count is driven by the WebSocket `recipe_shared` event — increment in Zustand on receive, reset to 0 on tab focus.
