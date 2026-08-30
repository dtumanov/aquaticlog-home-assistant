# AquaticLog for Home Assistant

The official AquaticLog integration adds every active aquarium as a Home
Assistant device and exposes its latest water parameters as read-only sensor
entities.

An active [AquaticLog Pro](https://aquaticlog.com/pricing) or AquaticLog Service
membership is required. Home Assistant 2025.8 or newer is supported.

[![Open your Home Assistant instance and open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=dtumanov&repository=aquaticlog-home-assistant&category=integration)

## What it provides

- One Home Assistant device per active aquarium
- A sensor for every recent Dashboard parameter
- Automatic Celsius and Fahrenheit conversion for temperature
- Measurement time, source, and AquaticLog warning attributes
- Automatic discovery of newly logged parameter kinds
- One account-level refresh every 10 minutes

The integration is read-only. It does not expose comments, reminders, social
data, or aquarium-controller credentials.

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
