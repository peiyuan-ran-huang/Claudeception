# Example: Complete Extraction Flow — moved from SKILL.md

Moved verbatim from `SKILL.md` § Example: Complete Extraction Flow on 2026-11-12 (v4.4.0); the heading stays in `SKILL.md` with a pointer here. The closing note on the necessity gate was added in v4.4.1. Step names refer to `SKILL.md` § Extraction Process.

## Example: Complete Extraction Flow

**Scenario**: While debugging a Next.js app, you discover that `getServerSideProps` errors
aren't showing in the browser console because they're server-side, and the actual error is
in the terminal.

**Step 1 - Check for Existing Skills**: No matching skills found.

**Step 2 - Identify the Knowledge**:
- Problem: Server-side errors don't appear in browser console
- Non-obvious aspect: Expected behavior for server-side code in Next.js
- Trigger: Generic error page with empty browser console

**Step 3 - Research Best Practices**:
Search: "Next.js getServerSideProps error handling best practices 2026"
- Found official docs on error handling
- Discovered recommended patterns for try-catch in data fetching
- Learned about error boundaries for server components

**Steps 4-6 - Structure and Save**:

**Extraction**:

```markdown
---
name: nextjs-server-side-error-debugging
description: |
  Debug getServerSideProps and getStaticProps errors in Next.js. Use when: 
  (1) Page shows generic error but browser console is empty, (2) API routes 
  return 500 with no details, (3) Server-side code fails silently. Check 
  terminal/server logs instead of browser for actual error messages.
author: Claude Code
version: 1.0.0
date: 2024-01-15
---

# Next.js Server-Side Error Debugging

## Problem
Server-side errors in Next.js don't appear in the browser console, making 
debugging frustrating when you're looking in the wrong place.

## Context / Trigger Conditions
- Page displays "Internal Server Error" or custom error page
- Browser console shows no errors
- Using getServerSideProps, getStaticProps, or API routes
- Error only occurs on navigation/refresh, not on client-side transitions

## Solution
1. Check the terminal where `npm run dev` is running—errors appear there
2. For production, check server logs (Vercel dashboard, CloudWatch, etc.)
3. Add try-catch with console.error in server-side functions for clarity
4. Use Next.js error handling: return `{ notFound: true }` or `{ redirect: {...} }` 
   instead of throwing

## Design Rules
- Always check terminal/server logs before browser console for SSR errors — this
  is the core diagnostic principle; looking in the browser first wastes debugging time
- Prefer structured error responses (`{ notFound: true }`, `{ redirect: {...} }`)
  over throwing — they produce actionable error states instead of generic error pages

## Failure Modes
- **Custom error boundaries masking errors**: If `_error.tsx` (or `_error.js`)
  swallows errors without logging, the terminal may also appear clean → inspect
  error boundary code for silent catches
- **Containerized/serverless deployments**: Server logs may route to container stdout
  rather than a visible terminal → check `docker logs`, provider dashboards (Vercel
  Functions, CloudWatch), or structured logging services

## Verification
After checking terminal, you should see the actual stack trace with file 
and line numbers.

## Example
User reports "Internal Server Error" on /dashboard. Browser console: empty.
Terminal shows: `TypeError: Cannot read property 'id' of undefined` at 
`pages/dashboard.tsx:15`. Root cause: database query returned null.

## Notes
- This applies to all server-side code in Next.js, not just data fetching
- In development, Next.js sometimes shows a modal with partial error info
- The `next.config.js` option `reactStrictMode` can cause double-execution
  that makes debugging confusing

## References
- [Next.js Data Fetching: getServerSideProps](https://nextjs.org/docs/pages/building-your-application/data-fetching/get-server-side-props)
- [Next.js Error Handling](https://nextjs.org/docs/pages/building-your-application/routing/error-handling)
```

> **Tentative path**: If Step 2.5 routes to tentative, skip Steps 3-6 and create a YAML note per
> `resources/instinct-template.yaml` with initial confidence 0.4. See Step 2.5 for the full flow.

> **Necessity gate**: before the skill above is saved, Step 6's necessity gate runs on it, and
> the save confirmation carries its outcome tag (KEEP or REFINE, in the form Step 6 gives). A
> RETRACT keeps the proposal as a tentative note instead of saving it.

