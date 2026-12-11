# How to Run Open-IMM (Reviewer & Collaborator Guide)

**No GitHub or command-line experience needed.** Pick whichever option matches how you prefer to run the workbench:

---

## Which Option Should I Pick?

| Option | Install Required? | Startup Time | Best For |
| :--- | :--- | :---: | :--- |
| **1A. Web Browser via GitHub Codespaces** *(Recommended Web Option)* | **None** (runs in browser) | ~1–2 min first launch | Full FastAPI + Python backend + React UI with zero software installed locally (works on this private repository). |
| **1B. Direct Web Link via GitHub Pages** *(if enabled by repo owner)* | **None** | Instant | Sharing a single direct URL once GitHub Pages is turned on in repository settings. |
| **2. Instant Local HTML File (`docs/index.html`)** *(Recommended Quick Local)* | **None** (any browser) | ~10 seconds | Downloading **1 single file** and double-clicking it — runs the full calibrated simulator directly in Chrome, Safari, Edge, or Firefox. |
| **3A. Full Local App with Docker Desktop** | Docker Desktop only | ~2 min | Running the complete multi-threaded Python server locally without managing Python or Node versions. |
| **3B. Full Local App with Python & Node.js** | Python 3.12+ & Node.js 22+ | ~2 min | Running locally on Mac, Windows, or Linux (`50,000+` trials or REST API inspection) using the ZIP download. |

---

## Option 1A — Run in Your Web Browser via GitHub Codespaces (Zero Install)

1. Accept your email invitation to view this repository on GitHub (requires signing into a free GitHub account).
2. On the main repository page, click the green **`<> Code`** button near the top right.
3. Click the **`Codespaces`** tab, then click **`Create codespace on main`**.
4. Wait ~1–2 minutes while GitHub automatically installs Python dependencies and builds the web app in the cloud.
5. Wait until the **`Open-IMM Web App`** terminal panel at the bottom prints `Uvicorn running on http://0.0.0.0:8000` (`Application startup complete.`), then click **"Open in Browser"** on the bottom-right notification popup — or click the **`PORTS`** tab next to **`TERMINAL`** and click the **globe icon** next to port **`8000`**.
   - *Tip:* When finished reviewing, close the tab and click **`...` → `Stop codespace`** under `<> Code → Codespaces` so you conserve GitHub's free monthly Codespaces hours.

---

## Option 1B — Direct Web Link via GitHub Pages (Optional Setup for Repo Owner)

If the repository owner enables GitHub Pages (**`Settings → Pages → Build and deployment: Deploy from a branch → main / /docs → Save`**), reviewers only need to click the GitHub Pages URL (or visit **Deployments → github-pages** on the right sidebar) — zero setup required.

---

## Option 2 — Instant Local Browser File (Zero Coding Tools, ~10 Seconds)

This option gives you all 4 tabs (Monte Carlo simulator, 18-factor comorbidity checklist, medical kit optimizer, 2023 ISS formulary, and V&V charts) inside a **single offline-capable HTML file**:

1. Click [`docs/index.html`](docs/index.html) in this repository.
2. In the top-right corner of the file preview bar, click the **Download raw file** (`↓`) button (or **`...` → `Download`**) and save `index.html` to your Desktop or Downloads folder.
3. **Double-click** the downloaded `index.html` file to open it in **Chrome, Safari, Edge, or Firefox**.

> *Note:* Option 2 runs a client-side JavaScript port of the engine (~`1,000`–`5,000` trials run quickly in your browser). If you want `50,000+`-trial high-precision backend sweeps or the FastAPI `/api/*` endpoints, use **Option 1A (Codespaces)** or **Option 3 (Full Local App)**.

---

## Option 3 — Full Local App on Your Computer (No `git` Commands Needed)

First, download the project as a regular ZIP file:
1. On the main repository page, click the green **`<> Code`** button → click **`Download ZIP`**.
2. Double-click / unzip `open-imm-main.zip` to extract the folder (e.g., into `Downloads/open-imm-main`).

### Option 3A — Using Docker Desktop (Easiest Full Backend)

1. Install and open [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Open **Terminal** (Mac/Linux) or **Command Prompt / PowerShell** (Windows) inside the unzipped `open-imm-main` folder:
   - *Mac shortcut:* Right-click the `open-imm-main` folder → **New Terminal at Folder**.
   - *Windows shortcut:* Open the `open-imm-main` folder, click the address bar at the top, type `cmd`, and press **Enter**.
3. Copy and paste these two commands:
   ```bash
   docker build -t open-imm .
   docker run --rm -p 8000:8000 open-imm
   ```
4. Once you see `Uvicorn running on http://0.0.0.0:8000`, open **[http://localhost:8000](http://localhost:8000)** in your browser.

---

### Option 3B — Using Python & Node.js (Mac, Linux, or Windows)

Install two standard free runtimes once if you don't already have them:
- [Python 3.12+](https://www.python.org/downloads/) *(Windows users: check **"Add Python to PATH"** during setup)*
- [Node.js 22 LTS](https://nodejs.org/) *(used once to bundle the React interface)*

#### Mac & Linux (`Terminal`)
1. Open **Terminal** inside the unzipped `open-imm-main` folder (right-click folder → **New Terminal at Folder**).
2. Run:
   ```bash
   pip install -r requirements.txt
   chmod +x run_webapp.sh
   ./run_webapp.sh
   ```
3. Open **[http://localhost:8000](http://localhost:8000)** in your browser.

#### Windows (`Command Prompt`)
1. Open the unzipped `open-imm-main` folder, click the File Explorer address bar, type `cmd`, and press **Enter**.
2. Run:
   ```bat
   pip install -r requirements.txt
   run_webapp.bat
   ```
3. Open **[http://localhost:8000](http://localhost:8000)** in your browser.

---

## 2-Minute Guided Tour of the Workbench

Once Open-IMM opens in your browser, explore the **4 tabs**:

1. **Mission Simulator (`Tab 1`):** Choose a preset mission (e.g., *Commercial LEO Capsule 14d*, *Commercial Station 180d w/ 60d Resupply*, or *Lunar South Pole Base 180d*), toggle **`IMM-100` (v4.1)** vs **`IMPACT-119` (2023)**, adjust crew size/sex/EVAs, edit per-condition incidence overrides, or toggle lunar EVA dust/DCS parameters and click **Run Simulation**.
2. **Commercial Comorbidities (`Tab 2`):** Check/uncheck any of the **18 commercial passenger comorbidities** (e.g., `age_60_69`, `afib_history`, `history_nephrolithiasis`, `elevated_cac_100_plus`) and run a **Common Random Numbers Marginal Waterfall** to see the isolated risk multiplier vs NASA's career astronaut baseline.
3. **Medical Kit Optimizer & 2023 Formulary (`Tab 3`):** Size kits by demand quantile (`P90`/`P95`/`P99`), run the mass/volume constrained Pareto optimizer, upload/import custom CSV kit manifests, and review drug expiration warnings against the **August 2023 ISS Formulary** (*Diaz et al., npj Microgravity 2024*).
4. **V&V vs. NASA Published Results (`Tab 4`):** Inspect parity tables against all 5 NASA calibration benchmarks **plus** the 30-scenario **Blind Hold-Out Validation** (`S-447`, `S-412`, `S-408`, `S-395`, `S-387`), or click **Run Live Check** to re-simulate benchmark parity on demand.

---

## Troubleshooting

- **"Error forwarding port" in GitHub Codespaces:**
  1. Wait until the **`Open-IMM Web App`** terminal panel at the bottom prints `Application startup complete.` (if it stopped, run `bash .devcontainer/start.sh` in the terminal).
  2. If your Codespace was created before the latest repository update, GitHub keeps the older container setup — delete it under **`<> Code` → `Codespaces` → `...` → `Delete`** and click **`Create codespace on main`** again (or press `Ctrl+Shift+P` / `Cmd+Shift+P` inside Codespaces → **`Codespaces: Rebuild Container`**).
  3. **Browser privacy / corporate network:** Codespaces forwarded URLs (`*.app.github.dev`) require third-party cookies for `github.dev`. Try Chrome or Edge, disable Safari **"Prevent cross-site tracking"** or Brave Shields for `github.dev`, or check the **`PORTS`** tab (right-click port `8000` to toggle visibility and click the globe icon). Behind a strict corporate firewall/VPN, use **Option 2 (`docs/index.html`)** with zero port forwarding.
- **"Permission denied: `./run_webapp.sh`" on Mac/Linux:** Run `bash run_webapp.sh` instead.
- **"Address already in use" on port `8000`:** Another local app is using port `8000`. Stop that app, or launch with `python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8080` and visit `http://localhost:8080`.
- **`python` / `pip` not found on Mac:** Use `python3 -m pip install -r requirements.txt`.
- **How do I stop the local server?** Click inside the Terminal / Command Prompt window and press **`Ctrl + C`**.
- **How do I stop a GitHub Codespace?** On GitHub, click **`<> Code` → `Codespaces` → `...` → `Stop codespace`**.
