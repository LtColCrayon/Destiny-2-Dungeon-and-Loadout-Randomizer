# Destiny 2 Dungeon & Build Randomizer

A live, per-encounter **Destiny 2 Dungeon & Loadout Randomizer** built with Python, Streamlit, and the Bungie.net API. It connects directly to your Destiny 2 account, reads your **pullable Collections** alongside your **Vault and Character Inventory**, and rolls rule-valid builds for every encounter of a dungeon run.

---

## Features

* **Bungie.net OAuth2 Integration:** Syncs your characters, Vault, unequipped inventory, and unlocked/pullable Collections items automatically.
* **Vault vs. Collections Tagging:** Marks whether each rolled weapon or armor piece is **Already in Vault / Inventory** or needs to be pulled in-game—complete with the exact **Collections menu path** (e.g., `Weapons > Kinetic > Hand Cannons`).
* **Per-Encounter Progression:** Roll a random dungeon (all 11 dungeons from *The Shattered Throne* through *Equilibrium*) or pick one manually, then generate fresh builds as you advance through each encounter.
* **Full Subclass Randomization:** Rolls Element (Solar, Void, Arc, Stasis, Strand, Prismatic), Super, Class Ability, Jump, Grenade, Melee, 2 Aspects, and the exact valid number of **Fragments** granted by your rolled Aspects.
* **Customizable Rules & Slot Locks:**
  * Choose between **Dungeon + Build** or **Dungeon Only** modes.
  * Lock your character class or randomize between Titan, Hunter, and Warlock.
  * Randomize **Everything**, **Weapons Only**, **Subclass Only**, or **Custom** slots.
  * Toggle **Double Primary / Double Special** weapons on or off.
  * Enforces Destiny 2's **1 Exotic Weapon + 1 Exotic Armor** limit automatically.
  * **Individual Lock Toggles:** Lock any rolled weapon, armor piece, or subclass to keep it across encounter rerolls.

---

## Quick Start (Windows `.exe` Release)

1. Download **`D2_Dungeon_Randomizer_v1.0.exe`** from the [Releases](../../releases) page.
2. Place the `.exe` in its own dedicated folder (it will create `manifest_cache/`, `bungie_tokens.json`, and local SSL certificates in that folder on first run).
3. Double-click **`D2_Dungeon_Randomizer_v1.0.exe`**.
4. Your browser will open to Bungie.net—sign in and click **Approve**.
   * *Note:* When redirected to `https://localhost:8080/callback`, your browser may display a security warning for the local self-signed SSL certificate. Click **Advanced -> Proceed to localhost (unsafe)** once to complete authorization.
5. Once authorized, the Streamlit interface will open automatically at `http://localhost:8501`.

### Verifying the `.exe` Checksum (Optional)
You can verify the integrity of your downloaded executable in PowerShell against the **SHA-256** hash listed on the Release page:

```powershell
Get-FileHash .\D2_Dungeon_Randomizer_v1.0.exe -Algorithm SHA256
```

---

## Running from Source (Developers)

### Prerequisites
* Python 3.11+
* A registered application on the [Bungie.net Developer Portal](https://bungie.net) configured as a **Public** OAuth client with:
  * **Redirect URL:** `https://localhost:8080/callback`
  * **Scope:** `ReadDestinyInventoryAndVault`

### Installation & Launch
1. Clone the repository:
   ```bash
   git clone https://github.com
   cd D2_Dungeon_Randomizer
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
pyinstaller --onefile --clean --name "D2_Dungeon_Randomizer_v1.0" --add-data "app.py;." --add-data "bungie_auth.py;." --add-data "bungie_api.py;." --add-data "manifest.py;." --add-data "randomizer.py;." --collect-all streamlit run_app.py
```

---

## Project Structure

```text
D2_Dungeon_Randomizer/
├── app.py               # Main Streamlit UI and encounter state tracker
├── bungie_auth.py       # Public OAuth2 login flow and local HTTPS redirect listener
├── bungie_api.py        # Bungie.net account lookup and collectible/inventory queries
├── manifest.py          # Destiny 2 Manifest downloader, cache manager, and Collections path resolver
├── randomizer.py        # Dungeon, subclass, weapon/armor rules, and slot lock logic
├── run_app.py           # PyInstaller entry-point wrapper for Streamlit
├── requirements.txt     # Python runtime dependencies
├── LICENSE              # MIT License
└── README.md            # Project documentation
```

---

## License & Disclaimer

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

*Disclaimer: Destiny 2, Bungie, and all related names, icons, and game data are trademarks of Bungie, Inc. This is an unofficial community fan project and is not affiliated with or endorsed by Bungie.*
