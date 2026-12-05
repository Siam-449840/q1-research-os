# Signing the desktop app (removes the macOS and Windows warnings)

Without a certificate the release builds are unsigned: macOS shows *"Apple could not verify ... is free of malware"*
and Windows shows SmartScreen *"Windows protected your PC"*. Users can still open the app (README, "First launch"),
but only signing removes the warning. The release workflow signs automatically once these repository secrets exist
(GitHub → Settings → Secrets and variables → Actions → New repository secret). Nothing changes until then.

## macOS: Developer ID + notarization (Apple Developer Program, USD 99 per year)

1. Join the Apple Developer Program, then in Xcode or developer.apple.com create a **Developer ID Application**
   certificate. Export it from Keychain Access as a `.p12` file with a password.
2. Make an app-specific password for your Apple ID at appleid.apple.com (Sign-In and Security).
3. Add the secrets:

| Secret | Value |
|---|---|
| `MACOS_CERT_P12` | `base64 -i DeveloperID.p12 \| pbcopy`, then paste |
| `MACOS_CERT_PASSWORD` | the `.p12` password |
| `MACOS_SIGN_IDENTITY` | e.g. `Developer ID Application: Your Name (TEAMID1234)` |
| `APPLE_ID` | your Apple ID email |
| `APPLE_TEAM_ID` | the 10-character team ID |
| `APPLE_APP_PASSWORD` | the app-specific password |

The build then signs the app with the hardened runtime (`packaging/macos/entitlements.plist`), notarizes the
`.dmg` with Apple, staples the ticket and checks it with `spctl`. The macOS app opens with no warning.

## Windows: a code-signing certificate

Any Authenticode code-signing certificate as a `.pfx` works (an OV certificate from a certificate authority; an EV
certificate or Microsoft's Trusted Signing service builds SmartScreen reputation fastest).

| Secret | Value |
|---|---|
| `WINDOWS_CERT_PFX_BASE64` | `base64 -i cert.pfx`, the whole output |
| `WINDOWS_CERT_PASSWORD` | the `.pfx` password |

The build signs `Q1 Research Studio.exe` (inside the installer and the portable zip) and the setup `.exe`.

## Linux

Linux shows no such warning; the `.deb` and `.tar.gz` need no signing. `SHA256SUMS.txt` lets anyone check a download.

Then push a new tag (`vX.Y.Z`, equal to `VERSION` in `bin/rosbase.py`) to publish signed builds.
