# AquaticLog for Home Assistant

The official AquaticLog integration adds every active aquarium as a Home
Assistant device and exposes its latest water parameters as read-only sensor
entities.

An active [AquaticLog Pro](https://www.aquaticlog.com/pricing) or AquaticLog Service
membership is required. Home Assistant 2025.8 or newer is supported.

[![Open your Home Assistant instance and open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=dtumanov&repository=aquaticlog-home-assistant&category=integration)

## What it provides

- One Home Assistant device per active aquarium
- A sensor for every recent Dashboard parameter
- Automatic Celsius and Fahrenheit conversion for temperature
- Measurement time, source, and AquaticLog warning attributes
- Automatic discovery of newly logged parameter kinds
- One account-level refresh every 10 minutes

AquaticLog parameter sensors remain read-only. You can also opt in to send room
CO₂ readings from Home Assistant to AquaticLog. This is off by default.

## Install with HACS

1. Select the **Open in HACS** button above.
2. Add this repository to HACS when prompted.
3. Download **AquaticLog** and restart Home Assistant.
4. Open **Settings → Devices & services**.
5. Select **Add integration**, search for **AquaticLog**, and connect your
   AquaticLog account.

If the button cannot open your Home Assistant instance, add
`https://github.com/dtumanov/aquaticlog-home-assistant` under **HACS →
Integrations → Custom repositories** and select **Integration** as the type.

## Manual installation

Copy `custom_components/aquaticlog` into the `custom_components` directory of
your Home Assistant configuration, restart Home Assistant, and add AquaticLog
from **Settings → Devices & services**.

## Compare room CO₂ with pH

Starting with 0.2.0, add a carbon dioxide sensor reporting in ppm to Home Assistant.
Then open **Settings → Devices & services → AquaticLog → Configure**. Choose an
active aquarium you own, select its room CO₂ sensor and save. Repeat for other
tanks, including tanks in the same room. Shared aquariums remain read-only.

Open **Parameters → pH** on the AquaticLog website. The chart shows room CO₂
on the right when there are readings in the displayed period. Use the checkbox
to hide the overlay. Only the owner can see room readings.

Home Assistant checks the latest report on setup and every ten minutes.
Only the concentration and Home Assistant report time are uploaded for the
selected aquarium. Unavailable or invalid sensors and reports over an hour old
are skipped. There is no historical backfill. To stop future imports, clear
the sensor field and save. Existing readings remain available.

## Connection details

Keep the server URL at `https://aquaticlog.com` and SSL verification enabled.
Enter the username or email and password used to sign in to AquaticLog. Home
Assistant stores the password in its config entry and sends it only to the
configured server over HTTPS.

New parameter kinds appear after the next refresh. When a reading becomes
older than AquaticLog Dashboard's one-month window, its sensor becomes
unavailable instead of retaining stale data.

## Support

- AquaticLog account or API questions: [support@aquaticlog.com](mailto:support@aquaticlog.com)
- Integration bugs: [open an issue](https://github.com/dtumanov/aquaticlog-home-assistant/issues)
