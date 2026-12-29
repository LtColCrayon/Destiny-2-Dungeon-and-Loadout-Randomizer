# Destiny 2 Dungeon & Build Randomizer

A live, per-encounter **Destiny 2 Dungeon & Loadout Randomizer** built with Python, Streamlit, and the Bungie.net API. It connects directly to your Destiny 2 account, reads your **pullable Collections** alongside your **Vault and Character Inventory**, and rolls rule-valid builds for every encounter—solo or synced across a 3-player Fireteam.

---

## 🌐 Live Web App (No Download Required)

Use the hosted version directly in your browser—supports both **Solo** runs and **3-Player Fireteam Sync** lobbies:

👉 **[Launch Destiny 2 Dungeon & Build Randomizer](https://d2dungeonrando.hatworks.net)**

*(Prefer running locally on your own PC without an internet host? Download the standalone Windows `.exe` from the [Latest Release](../../releases/latest).)*

---

## Features

* **Bungie.net OAuth2 Integration:** Syncs your characters, Vault, unequipped inventory, and unlocked/pullable Collections items automatically.
* **One-Click '/invite' Copy Boxes:** Copy '/invite BungieName#1234' commands directly from the sidebar or Fireteam Sync cards.
* **Fireteam Sync (Multiplayer Lobbies):** Host or join a shared Fireteam room (up to 3 Guardians) over the internet with optional custom room names, passwords, host kick controls, and live 3-second encounter/build syncing.
* **Persistent Dungeon & Encounter Tracking:** Automatically saves completed encounters and full dungeon clears to `progress_save.json` and excludes already-cleared dungeons from random rolls until all 11 dungeons are completed.
* **Vault vs. Collections Tagging:** Marks whether each rolled weapon or armor piece is **Already in Vault / Inventory** or needs to be pulled in-game—complete with the exact **Collections menu path** (e.g., `Weapons > Kinetic > Hand Cannons`).
* **Per-Encounter Progression:** Roll a random dungeon (all 11 dungeons from *The Shattered Throne* through *Equilibrium*) or pick one manually, then generate fresh builds as you advance through each encounter.
* **Full Subclass Randomization:** Rolls Element (Solar, Void, Arc, Stasis, Strand, Prismatic), Super, Class Ability, Jump, Grenade, Melee, 2 Aspects, and the exact valid number of **Fragments** granted by your rolled Aspects.
* **Per-Member Class & Subclass Preferences:** Fireteam lobby can set their own class and subclass independent of the Host.
* **Customizable Rules & Slot Locks:**
  * Choose between **Dungeon + Build** or **Dungeon Only** modes.
  * Lock your character class or randomize between Titan, Hunter, and Warlock.
  * Randomize **Everything**, **Weapons Only**, **Subclass Only**, or **Custom** slots.
  * Toggle **Double Primary / Double Special** weapons on or off.
  * Enforces Destiny 2's **1 Exotic Weapon + 1 Exotic Armor** limit automatically.
  * **Individual Lock Toggles:** Lock any rolled weapon, armor piece, or subclass to keep it across encounter rerolls (works independently per teammate in Fireteam Sync).
  * **Gear Source Filters:** Filter Weapons and Armor independently by Vault/Inventory Only, Collections Only, or Both.
  * **Item Restrictions & Used-Item Blocking:** Exclude items under Collections->Flair, ban specific named items via a searchable blocklist, and toggle Block Used Items so rolled gear isn't repeated.

---

## Quick Start (Windows `.exe` Release — Solo Mode)

1. Download **`D2_Dungeon_Randomizer_v1.3.1.exe`** from the [Releases](../../releases) page.
2. Place the `.exe` in its own dedicated folder (it will create `manifest_cache/`, `bungie_tokens.json`, and `progress_save.json` in that folder on first run).
3. Double-click **`D2_Dungeon_Randomizer_v1.3.1.exe`**.
4. Your browser will open to Bungie.net—sign in and click **Approve**.
   * *Note:* When redirected to `https://localhost:8080/callback`, your browser may display a security warning for the local self-signed SSL certificate. Click **Advanced -> Proceed to localhost (unsafe)** once to complete authorization.
5. Once authorized, the Streamlit interface will open automatically at `http://localhost:8501`.

### Verifying the `.exe` Checksum (Optional)
You can verify the integrity of your downloaded executable in PowerShell against the **SHA-256** hash listed on the Release page:

```powershell
Get-FileHash .\D2_Dungeon_Randomizer_v1.3.1.exe -Algorithm SHA256
```

---

## Self-Hosting Fireteam Sync (Multi-User Web Mode)

To host your own shared Fireteam Sync server for teammates over the internet (e.g., behind a reverse proxy or Cloudflare Tunnel):

1. In the [Bungie.net Developer Portal](https://bungie.net/en/Application), set your application's **Redirect URL** to your public HTTPS domain (including the trailing slash), such as:
   ```text
   https://example.com
   ```
2. Create a `.env` file in the same folder as `D2_Dungeon_Randomizer_v1.3.1.exe`:
   ```env
   BUNGIE_WEB_MODE=1
   BUNGIE_REDIRECT_URI=https://example.com
   ```
3. Double-click **`D2_Dungeon_Randomizer_v1.3.1.exe`** (or run `.\D2_Dungeon_Randomizer_v1.3.1.exe --web` in PowerShell). Streamlit will start in headless reverse-proxy mode on `http://127.0.0.1:8501` and isolate each teammate's OAuth session in browser memory.

---

## Running from Source (Developers)

### Prerequisites
* Python 3.11+
* A registered application on the [Bungie.net Developer Portal](https://bungie.net/en/Application) configured as a **Public** OAuth client with:
  * **Redirect URL:** `https://localhost:8080/callback` (for local mode) or `https://your-domain/` (for web mode)
  * **Scope:** `ReadDestinyInventoryAndVault`

### Installation & Launch
1. Clone the repository:
   ```bash
   git clone https://github.com
   cd Destiny-2-Dungeon-and-Loadout-Randomizer
   ```
2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Add your Bungie `PUBLIC_CLIENT_ID` and `PUBLIC_API_KEY` in `bungie_auth.py` (or create a `.env` file with `BUNGIE_CLIENT_ID` and `BUNGIE_API_KEY`).
5. Run the application:
   ```powershell
   streamlit run app.py
   ```

### Building the Standalone `.exe`
To compile your own Windows executable using PyInstaller:
```powershell
pip install pyinstaller
python -m PyInstaller --onefile --clean --name "D2_Dungeon_Randomizer_v1.3" `
  --add-data "app.py;." `
  --add-data "bungie_auth.py;." `
  --add-data "bungie_api.py;." `
  --add-data "manifest.py;." `
  --add-data "randomizer.py;." `
  --add-data "progress_tracker.py;." `
  --add-data "fireteam_sync.py;." `
  --add-data "localhost.pem;." `
  --add-data "localhost-key.pem;." `
  --collect-all streamlit `
  run_app.py
```

---

## Project Structure

```text
Destiny-2-Dungeon-and-Loadout-Randomizer/
├── app.py               # Main Streamlit UI, solo view, and Fireteam Sync auto-polling board
├── bungie_auth.py       # Dual-mode Public OAuth2 flow (local HTTPS callback & web session redirect)
├── bungie_api.py        # Bungie.net account lookup and collectible/inventory queries
├── fireteam_sync.py     # Thread-safe in-memory Fireteam lobby manager, passwords, and kick controls
├── manifest.py          # Destiny 2 Manifest downloader, cache manager, and Collections path resolver
├── progress_tracker.py  # Persistent encounter and full dungeon clear tracker (progress_save.json)
├── randomizer.py        # Dungeon, subclass, weapon/armor rules, and slot lock logic
├── run_app.py           # PyInstaller entry-point wrapper supporting local and --web server modes
├── localhost.pem        # Bundled self-signed SSL certificate for local OAuth callback
├── localhost-key.pem    # Bundled self-signed SSL private key for local OAuth callback
├── requirements.txt     # Python runtime dependencies
├── LICENSE              # MIT License
└── README.md            # Project documentation
```

---

## License & Disclaimer

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

*Disclaimer: Destiny 2, Bungie, and all related names, icons, and game data are trademarks of Bungie, Inc. This is an unofficial community fan project and is not affiliated with or endorsed by Bungie.*
