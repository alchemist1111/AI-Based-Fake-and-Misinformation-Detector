# Fake News Detector: client

React 19 + Vite + Tailwind v4 + Redux Toolkit (RTK Query). The access token lives in memory only; the refresh token is an HttpOnly cookie set by the server.

## Run locally

    npm install
    npm run dev

The dev server proxies `/api` to the Django server (see `vite.config.js`), so start the server first. Create `.env.local` with:

    VITE_GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com

## Test and check

    npm test
    npm run lint
    npm run build

## Deploy (Vercel)

1. Create a Vercel project from this `client` folder (framework: Vite).
2. In `vercel.json`, replace `YOUR-API-NAME.onrender.com` with the Render hostname of the server.
3. Set `VITE_GOOGLE_CLIENT_ID` in the Vercel project settings.
4. In Google Cloud, add the Vercel URL to the OAuth client's Authorized JavaScript origins.

The browser only ever talks to the Vercel origin. Vercel forwards `/api` to Render, so the cookies are first-party.