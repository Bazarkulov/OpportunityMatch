# Deploying OpportunityMatch (Render + Netlify)

```text
Netlify: website (frontend/)  ──►  Render: API (backend/)  ──►  Render: PostgreSQL
```

The repository already contains the configuration: `render.yaml` (API + database) and `netlify.toml`
(website). Deploying takes about 15 minutes, mostly waiting for builds.

**Before you start**
- These files must be on GitHub (`git push`); Render and Netlify deploy from GitHub.
- Render and Netlify need access to the repository. If the repository belongs to a teammate's GitHub
  account, either they connect it, or you fork it to your own account and deploy the fork.
- Render allows **one free PostgreSQL database per workspace**. If another project already uses yours,
  delete that database first or use another Render workspace.

---

## 1. Backend and database on Render

1. Go to https://dashboard.render.com → **New** → **Blueprint** → choose the OpportunityMatch repository.
2. Render reads `render.yaml` and shows two resources: `opportunitymatch-db` and `opportunitymatch-api`.
   It asks for **CORS_ORIGINS**. Enter `http://localhost:3000` for now (you fix this in step 3).
3. Click **Apply** and wait until `opportunitymatch-api` shows **Live** (5–10 minutes).
4. Open the API's address with `/health` at the end, e.g. `https://opportunitymatch-api.onrender.com/health`.
   It should show `{"status":"ok"}`. **Copy this API address** (without `/health`).

**Load the listings** (the new database starts empty):

5. In Render, open `opportunitymatch-api` → **Environment** and copy the value of **COLLECTION_ADMIN_TOKEN**.
6. Run this on your computer, replacing the two placeholders. It takes 1–3 minutes.

   Windows (PowerShell):
   ```powershell
   Invoke-RestMethod -Method Post -Uri "https://YOUR-API.onrender.com/api/collection/refresh" -Headers @{ "X-Collection-Key" = "YOUR-TOKEN" } -TimeoutSec 600
   ```
   macOS (Terminal):
   ```bash
   curl -X POST "https://YOUR-API.onrender.com/api/collection/refresh" -H "X-Collection-Key: YOUR-TOKEN" --max-time 600
   ```
   The answer should contain `status: completed` and about 430 records. Run it again whenever you want fresh listings.

## 2. Website on Netlify

1. Go to https://app.netlify.com → **Add new project** → **Import an existing project** → **GitHub** →
   choose the repository. Netlify reads `netlify.toml`, so the build settings fill themselves in
   (base directory `frontend`).
2. Before deploying, add an environment variable:
   **Key** `NEXT_PUBLIC_API_URL`, **Value** your Render API address, e.g. `https://opportunitymatch-api.onrender.com`
   (no `/` at the end).
3. Click **Deploy** and wait for **Published**. Copy the site address, e.g. `https://opportunitymatch.netlify.app`.
   You can change the name under **Site configuration → Change site name**.

## 3. Connect the two

The API only accepts requests from addresses listed in `CORS_ORIGINS`.

1. In Render, open `opportunitymatch-api` → **Environment** → edit **CORS_ORIGINS**.
2. Set it to your Netlify address, without `/` at the end. To keep local development working too, separate
   addresses with a comma: `https://opportunitymatch.netlify.app,http://localhost:3000`
3. **Save**. Render restarts the API (about a minute).

Open your Netlify address, register, fill in the profile and check the dashboard. Done.

---

## Good to know (free plans)

- **The API sleeps** after 15 minutes without visits; the next request takes up to a minute while it wakes up.
  Before a demo, open the `/health` address once and wait for `{"status":"ok"}`.
- **The free Render database expires 30 days after creation.** Enough for the course; Render emails before it happens.
- **The API address is built into the website.** If `NEXT_PUBLIC_API_URL` changes, redeploy on Netlify
  (**Deploys → Trigger deploy → Clear cache and deploy site**).
- New commits on GitHub deploy automatically on both services.

## Troubleshooting

| Problem | Fix |
|---|---|
| Website: "Cannot reach the OpportunityMatch server" | The API is waking up: wait a minute and reload. If it persists, check `NEXT_PUBLIC_API_URL` on Netlify and redeploy |
| Browser console shows a **CORS** error | `CORS_ORIGINS` on Render must match the Netlify address exactly: `https`, no `/` at the end |
| Dashboard and feed are empty | Load the listings (section 1, steps 5–6) |
| Loading listings answers **403** | The `X-Collection-Key` value differs from `COLLECTION_ADMIN_TOKEN` |
| Render build fails | Open the build log; the Python version is set by `PYTHON_VERSION` in `render.yaml` |
| Netlify build fails | Open the deploy log; the base directory must be `frontend` (set by `netlify.toml`) |
